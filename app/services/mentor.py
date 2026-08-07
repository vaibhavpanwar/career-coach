from collections.abc import Iterator
from decimal import Decimal
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.helpers.mentor_chat import EMPTY_REPLY, chat, chat_stream
from app.helpers.mentor_context import list_context_options, resolve_context_refs
from app.helpers.mentor_history import (
    HistoryWindow,
    build_history_window,
    ensure_conversation_summary,
)
from app.models.mentor import MentorConversation, MentorMessage, MessageRole
from app.prompts.prompts import MENTOR_CHAT
from app.schemas.mentor import (
    ContextOptionsResponse,
    ContextRef,
    ContextRefType,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    MessageResponse,
)

# Soft lock TTL — stale busy_at is ignored so a crashed stream cannot wedge a chat
BUSY_TTL = timedelta(minutes=5)


def _get_owned_conversation(
    conversation_id: int, user_id: int, db: Session
) -> MentorConversation:
    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


def _acquire_conversation(
    conversation_id: int, user_id: int, db: Session
) -> MentorConversation:
    """
    Row lock + busy_at flag so two in-flight replies cannot run on the same chat.
    busy_at survives commits (needed for SSE); TTL recovers from crashes.
    """
    conv = db.scalar(
        select(MentorConversation)
        .where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
        .with_for_update()
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    now = datetime.now(UTC)
    if conv.busy_at is not None and now - conv.busy_at < BUSY_TTL:
        raise AppError(
            "This conversation is already generating a reply. Try again in a moment.",
            code="CONVERSATION_BUSY",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retryable=True,
        )

    conv.busy_at = now
    db.commit()
    db.refresh(conv)
    return conv


def _release_conversation(conv: MentorConversation, db: Session) -> None:
    try:
        row = db.scalar(
            select(MentorConversation).where(MentorConversation.id == conv.id)
        )
        if row is not None:
            row.busy_at = None
            db.commit()
    except Exception:
        db.rollback()


def _window_for(
    conv: MentorConversation,
    *,
    user_id: int,
    db: Session,
    commit_summary: bool = False,
) -> HistoryWindow:
    window = build_history_window(conv)
    if not window.needs_summarize:
        return window
    return ensure_conversation_summary(
        conv,
        window,
        user_id=user_id,
        db=db,
        commit=commit_summary,
    )


def _touch_conversation(
    conv: MentorConversation,
    *,
    message: str,
    cost_usd: Decimal | None,
) -> None:
    conv.updated_at = datetime.now(UTC)
    if cost_usd is not None:
        conv.total_cost_usd = (conv.total_cost_usd or Decimal(0)) + cost_usd
    if conv.title in (None, "New chat") and message.strip():
        conv.title = message.strip()[:80]


def _persist_assistant(
    conv: MentorConversation,
    *,
    reply: str,
    tools_used: list[str] | None,
    model: str | None,
    prompt_version: str | None,
    tokens_in: int | None,
    tokens_out: int | None,
    cost_usd: Decimal | None,
    latency_ms: int | None,
    finish_reason: str | None,
    context_tokens: int | None = None,
    context_limit: int | None = None,
) -> MentorMessage:
    return MentorMessage(
        conversation_id=conv.id,
        role=MessageRole.ASSISTANT,
        content=reply,
        tools_used=tools_used or None,
        model=model,
        prompt_version=prompt_version,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
        finish_reason=finish_reason,
        context_tokens=context_tokens,
        context_limit=context_limit,
    )


def send_message(
    conversation_id: int,
    user_id: int,
    message: str,
    db: Session,
    context_refs: list[ContextRef],
) -> MessageResponse:
    conv = _acquire_conversation(conversation_id, user_id, db)
    try:
        resolved = resolve_context_refs(context_refs or [], user_id=user_id, db=db)
        window = _window_for(conv, user_id=user_id, db=db, commit_summary=False)

        db.add(
            MentorMessage(
                conversation_id=conv.id,
                role=MessageRole.USER,
                content=message,
                attachments=resolved.refs_used or None,
            )
        )
        db.flush()

        result = chat(
            user_id=user_id,
            message=message,
            db=db,
            history=window.history,
            context_blocks=resolved.blocks,
            conversation_summary=window.summary,
        )

        assistant_msg = _persist_assistant(
            conv,
            reply=result.reply,
            tools_used=result.tools_used,
            model=result.model,
            prompt_version=result.prompt_version,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            cost_usd=result.cost_usd,
            latency_ms=result.latency_ms,
            finish_reason=result.finish_reason,
            context_tokens=result.context_tokens,
            context_limit=result.context_limit,
        )
        db.add(assistant_msg)
        _touch_conversation(conv, message=message, cost_usd=result.cost_usd)
        conv.busy_at = None
        db.commit()
        db.refresh(assistant_msg)

        return MessageResponse.model_validate(assistant_msg).model_copy(
            update={"attachments": resolved.refs_used or None}
        )
    except Exception:
        _release_conversation(conv, db)
        raise


def send_message_stream(
    conversation_id: int,
    user_id: int,
    message: str,
    db: Session,
    context_refs: list[ContextRef],
) -> Iterator[tuple[str, dict]]:
    """
    Acquire lock synchronously (so CONVERSATION_BUSY is HTTP 429, not a broken SSE),
    then return an iterator of (event, payload) for StreamingResponse.
    """
    conv = _acquire_conversation(conversation_id, user_id, db)

    def events() -> Iterator[tuple[str, dict]]:
        try:
            resolved = resolve_context_refs(
                context_refs or [], user_id=user_id, db=db
            )
            window = _window_for(
                conv, user_id=user_id, db=db, commit_summary=True
            )

            user_msg = MentorMessage(
                conversation_id=conv.id,
                role=MessageRole.USER,
                content=message,
                attachments=resolved.refs_used or None,
            )
            db.add(user_msg)
            db.commit()

            yield (
                "meta",
                {
                    "conversation_id": conv.id,
                    "user_message_id": user_msg.id,
                    "attachments": resolved.refs_used,
                    "used_summary": bool(window.summary),
                    "history_messages": len(window.history),
                },
            )

            final: dict | None = None
            streamed_reply = ""
            finish_reason = "error"

            try:
                for event, payload in chat_stream(
                    user_id=user_id,
                    message=message,
                    db=db,
                    history=window.history,
                    context_blocks=resolved.blocks,
                    conversation_summary=window.summary,
                ):
                    if event == "token":
                        streamed_reply += payload.get("text") or ""
                        yield (event, payload)
                    elif event in ("tool_start", "tool_end"):
                        yield (event, payload)
                    elif event == "done":
                        final = payload
                        finish_reason = payload.get("finish_reason") or "stop"
                    elif event == "error":
                        finish_reason = "error"
                        yield (event, payload)
            except Exception as exc:
                finish_reason = "error"
                yield ("error", {"detail": str(exc)})

            reply = (final or {}).get("reply") or streamed_reply.strip()
            if not reply:
                reply = (
                    "Something went wrong while generating a reply."
                    if finish_reason == "error"
                    else EMPTY_REPLY
                )

            cost_raw = (final or {}).get("cost_usd")
            cost_usd = Decimal(str(cost_raw)) if cost_raw is not None else None

            assistant_msg = _persist_assistant(
                conv,
                reply=reply,
                tools_used=(final or {}).get("tools_used"),
                model=(final or {}).get("model") or settings.openai_model,
                prompt_version=(final or {}).get("prompt_version")
                or MENTOR_CHAT.version,
                tokens_in=(final or {}).get("tokens_in"),
                tokens_out=(final or {}).get("tokens_out"),
                cost_usd=cost_usd,
                latency_ms=(final or {}).get("latency_ms"),
                finish_reason=finish_reason,
                context_tokens=(final or {}).get("context_tokens"),
                context_limit=(final or {}).get("context_limit"),
            )
            db.add(assistant_msg)
            _touch_conversation(conv, message=message, cost_usd=cost_usd)
            conv.busy_at = None
            db.commit()
            db.refresh(assistant_msg)

            remaining = None
            if (
                assistant_msg.context_tokens is not None
                and assistant_msg.context_limit is not None
            ):
                remaining = max(
                    0, assistant_msg.context_limit - assistant_msg.context_tokens
                )

            yield (
                "done",
                {
                    **(final or {}),
                    "reply": reply,
                    "assistant_message_id": assistant_msg.id,
                    "attachments": resolved.refs_used,
                    "finish_reason": finish_reason,
                    "tools_used": assistant_msg.tools_used or [],
                    "model": assistant_msg.model,
                    "prompt_version": assistant_msg.prompt_version,
                    "latency_ms": assistant_msg.latency_ms,
                    "context_tokens": assistant_msg.context_tokens,
                    "context_limit": assistant_msg.context_limit,
                    "context_remaining": remaining,
                },
            )
        except Exception:
            _release_conversation(conv, db)
            raise

    return events()


def get_context_options(
    user_id: int,
    db: Session,
    *,
    type: ContextRefType | None = None,
    trigger: str | None = None,
    q: str | None = None,
    limit: int = 30,
) -> ContextOptionsResponse:
    return list_context_options(
        user_id,
        db,
        type=type,
        trigger=trigger,
        q=q,
        limit=limit,
    )


def create_conversation(
    user_id: int, data: ConversationCreate, db: Session
) -> ConversationResponse:
    conv = MentorConversation(user_id=user_id, title=data.title or "New chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationResponse.model_validate(conv)


def list_conversations(user_id: int, db: Session) -> list[ConversationResponse]:
    rows = db.scalars(
        select(MentorConversation)
        .where(MentorConversation.user_id == user_id)
        .order_by(MentorConversation.updated_at.desc())
    ).all()
    return [ConversationResponse.model_validate(r) for r in rows]


def get_conversation(
    conversation_id: int, user_id: int, db: Session
) -> ConversationDetailResponse:
    conv = _get_owned_conversation(conversation_id, user_id, db)
    return ConversationDetailResponse.model_validate(conv)
