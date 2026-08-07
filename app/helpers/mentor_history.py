"""Conversation history windowing + rolling summary for mentor chat."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import AiFeatures
from app.models.mentor import MentorConversation, MentorMessage
from app.prompts.prompts import MENTOR_SUMMARY
from app.services.llm_ledger import record_llm_call

logger = logging.getLogger(__name__)

# ~6 user/assistant turns kept verbatim
DEFAULT_WINDOW_MESSAGES = 12
_MAX_MSG_CHARS = 1500


@dataclass
class HistoryWindow:
    history: list[dict]  # verbatim messages for the LLM
    summary: str | None  # inject before history when set
    needs_summarize: bool
    messages_to_summarize: list[MentorMessage]


def _to_dicts(msgs: list[MentorMessage]) -> list[dict]:
    return [{"role": m.role.value, "content": m.content} for m in msgs]


def _unsummarized_older(
    conv: MentorConversation,
    older: list[MentorMessage],
) -> list[MentorMessage]:
    """Older messages not yet folded into `conv.summary`."""
    cursor_id = conv.summarized_upto_message_id
    if not conv.summary or cursor_id is None:
        return list(older)
    for i, m in enumerate(older):
        if m.id == cursor_id:
            return list(older[i + 1 :])
    # Cursor missing (deleted?) — re-fold all older
    return list(older)


def _older_covered_by_summary(
    conv: MentorConversation,
    older: list[MentorMessage],
) -> bool:
    if not conv.summary or not older:
        return False
    return conv.summarized_upto_message_id == older[-1].id


def build_history_window(
    conv: MentorConversation,
    *,
    window_size: int = DEFAULT_WINDOW_MESSAGES,
) -> HistoryWindow:
    """
    Split conversation into optional summary + last `window_size` messages.

    If a summary refresh is needed, `needs_summarize` is True. Callers should
    run `ensure_conversation_summary` before chatting so the model sees the
    compressed window instead of the full transcript.
    """
    msgs = list(conv.messages)
    window_size = max(1, window_size)

    if len(msgs) <= window_size:
        return HistoryWindow(
            history=_to_dicts(msgs),
            summary=None,
            needs_summarize=False,
            messages_to_summarize=[],
        )

    recent = msgs[-window_size:]
    older = msgs[:-window_size]

    if _older_covered_by_summary(conv, older):
        return HistoryWindow(
            history=_to_dicts(recent),
            summary=conv.summary,
            needs_summarize=False,
            messages_to_summarize=[],
        )

    to_summarize = _unsummarized_older(conv, older)
    # Safe fallback until ensure_conversation_summary runs: keep full transcript
    return HistoryWindow(
        history=_to_dicts(msgs),
        summary=None,
        needs_summarize=True,
        messages_to_summarize=to_summarize,
    )


def _format_turns_for_summary(msgs: list[MentorMessage]) -> str:
    lines: list[str] = []
    for m in msgs:
        body = (m.content or "").strip()
        if len(body) > _MAX_MSG_CHARS:
            body = body[:_MAX_MSG_CHARS] + "…"
        lines.append(f"{m.role.value.upper()}: {body}")
    return "\n\n".join(lines)


def summarize_messages(
    *,
    messages: list[MentorMessage],
    existing_summary: str | None,
    user_id: int,
) -> str:
    """LLM: fold turns into a rolling summary string."""
    client = OpenAI(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )
    turns = _format_turns_for_summary(messages)
    user_content = ""
    if existing_summary:
        user_content += f"Existing summary:\n{existing_summary}\n\n"
    user_content += f"New turns to merge:\n{turns}"

    model = settings.openai_model
    llm_messages = [
        {"role": "system", "content": MENTOR_SUMMARY.system},
        {"role": "user", "content": user_content},
    ]
    started = time.perf_counter()
    resp = None
    error: Exception | None = None
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=llm_messages,
            temperature=0.2,
        )
        text = (resp.choices[0].message.content or "").strip()
        if not text:
            raise ValueError("Empty summary from model")
        return text
    except Exception as exc:
        error = exc
        raise
    finally:
        usage = getattr(resp, "usage", None) if resp else None
        record_llm_call(
            feature=AiFeatures.MENTOR_SUMMARY,
            model=model,
            prompt_version=MENTOR_SUMMARY.version,
            user_id=user_id,
            messages=llm_messages,
            response=(
                resp.choices[0].message.model_dump(exclude_none=True) if resp else None
            ),
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            latency_ms=int((time.perf_counter() - started) * 1000),
            error=error,
        )


def ensure_conversation_summary(
    conv: MentorConversation,
    window: HistoryWindow,
    *,
    user_id: int,
    db: Session,
    commit: bool = False,
) -> HistoryWindow:
    """
    If the window needs a refresh, summarize pending older turns, persist
    summary + cursor, and return a rebuilt window (summary + last N).
    On LLM failure, return the original window (full history fallback).
    """
    if not window.needs_summarize or not window.messages_to_summarize:
        return window

    try:
        new_summary = summarize_messages(
            messages=window.messages_to_summarize,
            existing_summary=conv.summary,
            user_id=user_id,
        )
    except Exception:
        logger.exception(
            "mentor summary failed conversation_id=%s; using full history",
            conv.id,
        )
        return window

    conv.summary = new_summary
    conv.summarized_upto_message_id = window.messages_to_summarize[-1].id
    db.add(conv)
    db.flush()
    if commit:
        db.commit()
        db.refresh(conv)

    return build_history_window(conv)
