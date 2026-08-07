"""Conversation history windowing for mentor chat.

Task 8a: build the window + flag when a summary refresh is needed.
Task 8b (later): LLM-summarize `messages_to_summarize` and persist cursor.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.mentor import MentorConversation, MentorMessage

# ~6 user/assistant turns
DEFAULT_WINDOW_MESSAGES = 12


@dataclass
class HistoryWindow:
    history: list[dict]  # verbatim messages for the LLM
    summary: str | None  # inject before history when set
    needs_summarize: bool
    messages_to_summarize: list[MentorMessage]


def _to_dicts(msgs: list[MentorMessage]) -> list[dict]:
    return [{"role": m.role.value, "content": m.content} for m in msgs]


def _older_covered_by_summary(
    conv: MentorConversation,
    older: list[MentorMessage],
) -> bool:
    """True when summary text exists and cursor points at (or past) last older msg."""
    if not conv.summary or not older:
        return False
    cursor_id = conv.summarized_upto_message_id
    if cursor_id is None:
        return False
    last_older_id = older[-1].id
    # Cursor must be the last older message (fully caught up) or any id in older
    # that is the last one — require exact catch-up on last older row.
    return cursor_id == last_older_id


def build_history_window(
    conv: MentorConversation,
    *,
    window_size: int = DEFAULT_WINDOW_MESSAGES,
) -> HistoryWindow:
    """
    Split conversation into:
      - optional summary (compressed past)
      - last `window_size` messages verbatim

    Until Task 8b runs, if a summary is missing/stale we keep the full
    history so the model does not lose context.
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

    # Overflow but no usable summary yet — flag for 8b, keep full history for now
    return HistoryWindow(
        history=_to_dicts(msgs),
        summary=None,
        needs_summarize=True,
        messages_to_summarize=list(older),
    )
