from decimal import Decimal
import json
import time

from fastapi import HTTPException, status
from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.core.constants import AiFeatures
from app.helpers.mentor_context import list_context_options, resolve_context_refs
from app.helpers.pricing import estimate_cost
from app.models.mentor import MentorMessage, MessageRole
from app.prompts.prompts import MENTOR_CHAT
from app.schemas.mentor import ContextRef, ContextRefType, MessageResponse

from app.core.config import settings
from app.helpers.mentor_tools import TOOL_DEFINITIONS, run_tool
from app.models.mentor import MentorConversation
from app.schemas.mentor import (
    ContextOptionsResponse,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    MentorChatResponse,
)
from app.services.llm_ledger import record_llm_call


def _final_reply(msg) -> str:
    """Local reasoning models sometimes leave content empty and put text in reasoning."""
    reply = (msg.content or "").strip()
    if not reply:
        reply = (getattr(msg, "reasoning", None) or "").strip()
    if not reply and hasattr(msg, "model_dump"):
        dumped = msg.model_dump(exclude_none=True)
        reply = (dumped.get("reasoning") or "").strip()
    if not reply:
        reply = "I looked up your data but returned an empty answer. Please try again."
    return reply


def chat(
    user_id: int,
    message: str,
    db: Session,
    *,
    history: list[dict] | None = None,
    max_rounds: int = 5,
    context_blocks: list[str] | None = None,
) -> MentorChatResponse:
    client = OpenAI(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )
    messages: list[dict] = [
        {"role": "system", "content": MENTOR_CHAT.system},
    ]
    if history:
        messages.extend(history)
    if context_blocks:
        messages.append(
            {
                "role": "user",
                "content": "Attached context (authoritative):\n\n"
                + "\n\n".join(context_blocks),
            }
        )
    messages.append({"role": "user", "content": message})

    tools_used: list[str] = []
    total_prompt = 0
    total_completion = 0
    total_latency = 0
    total_cost = Decimal("0")
    saw_usage = False

    for _ in range(max_rounds):
        model = settings.openai_model
        started = time.perf_counter()
        resp = None
        error: Exception | None = None

        try:
            resp = client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
        except Exception as exc:
            error = exc
            raise
        finally:
            usage = getattr(resp, "usage", None) if resp else None
            pt = getattr(usage, "prompt_tokens", None)
            ct = getattr(usage, "completion_tokens", None)
            lat = int((time.perf_counter() - started) * 1000)
            total_latency += lat
            if pt is not None and ct is not None:
                # accumulate user's per message metric
                saw_usage = True
                total_prompt += pt
                total_completion += ct
                piece = estimate_cost(model, pt, ct)
                if piece is not None:
                    total_cost += piece

            record_llm_call(
                feature=AiFeatures.MENTOR_CHAT,
                model=model,
                prompt_version=MENTOR_CHAT.version,
                user_id=user_id,
                messages=messages,
                response=resp.choices[0].message.model_dump(exclude_none=True)
                if resp
                else None,
                prompt_tokens=getattr(usage, "prompt_tokens", None),
                completion_tokens=getattr(usage, "completion_tokens", None),
                latency_ms=int((time.perf_counter() - started) * 1000),
                error=error,
            )

        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            return MentorChatResponse(
                reply=_final_reply(msg),
                tools_used=tools_used,
                model=settings.openai_model,
                prompt_version=MENTOR_CHAT.version,
                tokens_in=total_prompt if saw_usage else None,
                tokens_out=total_completion if saw_usage else None,
                cost_usd=total_cost if saw_usage else None,
                latency_ms=total_latency,
                finish_reason="stop",
            )

        for call in msg.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments or "{}")
            tools_used.append(name)
            result = run_tool(name, user_id, db, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result,
                }
            )

    return MentorChatResponse(
        reply="Tool-call limit reached. Try a more specific question.",
        tools_used=tools_used,
        prompt_version=MENTOR_CHAT.version,
        tokens_in=total_prompt if saw_usage else None,
        tokens_out=total_completion if saw_usage else None,
        cost_usd=total_cost if saw_usage else None,
        latency_ms=total_latency,
        finish_reason="stop",
    )


def send_message(
    conversation_id: int,
    user_id: int,
    message: str,
    db: Session,
    context_refs: list[ContextRef],
) -> MessageResponse:

    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    resolved = resolve_context_refs(context_refs or [], user_id=user_id, db=db)

    # history for LLM
    history = [
        {"role": m.role.value, "content": m.content}
        for m in conv.messages  # ordered by model relationship
    ]

    user_msg = MentorMessage(
        conversation_id=conv.id,
        role=MessageRole.USER,
        content=message,
        attachments=resolved.refs_used or None,
    )
    db.add(user_msg)
    db.flush()

    result = chat(
        user_id=user_id,
        message=message,
        db=db,
        history=history,
        context_blocks=resolved.blocks,
    )

    assistant_msg = MentorMessage(
        conversation_id=conv.id,
        role=MessageRole.ASSISTANT,
        content=result.reply,
        tools_used=result.tools_used or None,
        model=result.model,
        prompt_version=result.prompt_version,
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
        finish_reason=result.finish_reason,
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(timezone.utc)

    if result.cost_usd is not None:
        conv.total_cost_usd = (conv.total_cost_usd or Decimal("0")) + result.cost_usd

    # optional: fset chat name on first message
    if conv.title in (None, "New chat") and message.strip():
        conv.title = message.strip()[:80]

    db.commit()
    db.refresh(assistant_msg)
    return MessageResponse.model_validate(assistant_msg).model_copy(
        update={"attachments": resolved.refs_used or None}
    )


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
    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return ConversationDetailResponse.model_validate(conv)
