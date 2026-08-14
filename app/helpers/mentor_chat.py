"""Mentor LLM loop helpers — keep services thin (persist / HTTP only)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
import json
import time
from typing import Any

from openai import OpenAI
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import AiFeatures
from app.helpers.mentor_tools import TOOL_DEFINITIONS, run_tool
from app.helpers.pricing import context_remaining, estimate_cost, get_context_limit
from app.prompts.prompts import MENTOR_CHAT
from app.schemas.mentor import MentorChatResponse
from app.services.llm_ledger import record_llm_call

EMPTY_REPLY = "I looked up your data but returned an empty answer. Please try again."
TOOL_LIMIT_REPLY = "Tool-call limit reached. Try a more specific question."
DEFAULT_MAX_ROUNDS = 5
STREAM_OPTIONS = {"include_usage": True}


@dataclass
class TurnMetrics:
    """Per user-turn totals across tool rounds."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    cost_usd: Decimal = field(default_factory=lambda: Decimal("0"))
    saw_usage: bool = False
    tools_used: list[str] = field(default_factory=list)
    # Last round's prompt size = how full the context window was
    last_prompt_tokens: int | None = None

    def add_usage(
        self,
        *,
        model: str,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        latency_ms: int,
    ) -> None:
        self.latency_ms += latency_ms
        if prompt_tokens is not None:
            self.last_prompt_tokens = prompt_tokens
        if prompt_tokens is None and completion_tokens is None:
            return
        if prompt_tokens is not None and completion_tokens is not None:
            self.saw_usage = True
            self.prompt_tokens += prompt_tokens
            self.completion_tokens += completion_tokens
            piece = estimate_cost(model, prompt_tokens, completion_tokens)
            if piece is not None:
                self.cost_usd += piece

    def as_observability(self, *, model: str, finish_reason: str) -> dict[str, Any]:
        # Context meter only when the provider returned usage (stream final chunk).
        ctx = self.last_prompt_tokens
        limit = get_context_limit(model) if ctx is not None else None
        return {
            "model": model,
            "prompt_version": MENTOR_CHAT.version,
            "tokens_in": self.prompt_tokens if self.saw_usage else None,
            "tokens_out": self.completion_tokens if self.saw_usage else None,
            "cost_usd": self.cost_usd if self.saw_usage else None,
            "latency_ms": self.latency_ms,
            "finish_reason": finish_reason,
            "tools_used": list(self.tools_used),
            "context_tokens": ctx,
            "context_limit": limit,
            "context_remaining": context_remaining(ctx, limit),
        }


def make_client() -> OpenAI:
    return OpenAI(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )


def build_chat_messages(
    message: str,
    *,
    history: list[dict] | None = None,
    context_blocks: list[str] | None = None,
    conversation_summary: str | None = None,
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": MENTOR_CHAT.system}]
    if conversation_summary:
        messages.append(
            {
                "role": "user",
                "content": (
                    "Conversation so far (summary of earlier turns):\n"
                    f"{conversation_summary}"
                ),
            }
        )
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
    return messages


def final_reply_from_message(msg: Any) -> str:
    """Local reasoning models sometimes leave content empty and put text in reasoning."""
    reply = (msg.content or "").strip()
    if not reply:
        reply = (getattr(msg, "reasoning", None) or "").strip()
    if not reply and hasattr(msg, "model_dump"):
        dumped = msg.model_dump(exclude_none=True)
        reply = (dumped.get("reasoning") or "").strip()
    return reply or EMPTY_REPLY


def _merge_tool_delta(
    tool_acc: dict[int, dict[str, str]],
    tool_calls: Any,
) -> None:
    for tc in tool_calls:
        idx = tc.index if tc.index is not None else 0
        slot = tool_acc.setdefault(idx, {"id": "", "name": "", "arguments": ""})
        if tc.id:
            slot["id"] = tc.id
        if tc.function:
            if tc.function.name:
                slot["name"] = tc.function.name
            if tc.function.arguments:
                slot["arguments"] += tc.function.arguments


def _assistant_tool_message(
    content_parts: list[str],
    tool_acc: dict[int, dict[str, str]],
) -> dict:
    return {
        "role": "assistant",
        "content": "".join(content_parts) or None,
        "tool_calls": [
            {
                "id": t["id"] or f"call_{idx}",
                "type": "function",
                "function": {
                    "name": t["name"],
                    "arguments": t["arguments"] or "{}",
                },
            }
            for idx, t in sorted(tool_acc.items())
        ],
    }


def _run_accumulated_tools(
    *,
    tool_acc: dict[int, dict[str, str]],
    user_id: int,
    db: Session,
    messages: list[dict],
    metrics: TurnMetrics,
) -> Iterator[tuple[str, dict]]:
    """Execute tools, append tool results to messages, yield tool_start/tool_end."""
    for idx, t in sorted(tool_acc.items()):
        name = t["name"]
        call_id = t["id"] or f"call_{idx}"
        args = json.loads(t["arguments"] or "{}")
        metrics.tools_used.append(name)
        yield ("tool_start", {"name": name})
        result = run_tool(name, user_id, db, args)
        yield ("tool_end", {"name": name})
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "content": result,
            }
        )


def _done_payload(
    metrics: TurnMetrics,
    *,
    model: str,
    reply: str,
    finish_reason: str,
) -> dict[str, Any]:
    obs = metrics.as_observability(model=model, finish_reason=finish_reason)
    cost = obs["cost_usd"]
    return {
        **obs,
        "reply": reply,
        # SSE JSON: stringify Decimal
        "cost_usd": str(cost) if cost is not None else None,
    }


def _record_round(
    *,
    user_id: int,
    model: str,
    messages: list[dict],
    response: Any,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    latency_ms: int,
    error: Exception | None,
) -> None:
    record_llm_call(
        feature=AiFeatures.MENTOR_CHAT,
        model=model,
        prompt_version=MENTOR_CHAT.version,
        user_id=user_id,
        messages=messages,
        response=response,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
        error=error,
    )


def chat(
    user_id: int,
    message: str,
    db: Session,
    *,
    history: list[dict] | None = None,
    max_rounds: int = DEFAULT_MAX_ROUNDS,
    context_blocks: list[str] | None = None,
    conversation_summary: str | None = None,
) -> MentorChatResponse:
    client = make_client()
    messages = build_chat_messages(
        message,
        history=history,
        context_blocks=context_blocks,
        conversation_summary=conversation_summary,
    )
    metrics = TurnMetrics()
    model = settings.openai_model

    for _ in range(max_rounds):
        started = time.perf_counter()
        resp = None
        error: Exception | None = None
        try:
            resp = client.chat.completions.create(
                model=model,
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
            metrics.add_usage(
                model=model, prompt_tokens=pt, completion_tokens=ct, latency_ms=lat
            )
            _record_round(
                user_id=user_id,
                model=model,
                messages=messages,
                response=(
                    resp.choices[0].message.model_dump(exclude_none=True)
                    if resp
                    else None
                ),
                prompt_tokens=pt,
                completion_tokens=ct,
                latency_ms=lat,
                error=error,
            )

        assert resp is not None
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            obs = metrics.as_observability(model=model, finish_reason="stop")
            return MentorChatResponse(
                reply=final_reply_from_message(msg),
                **obs,
            )

        for call in msg.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments or "{}")
            metrics.tools_used.append(name)
            result = run_tool(name, user_id, db, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result,
                }
            )

    obs = metrics.as_observability(model=model, finish_reason="tool_limit")
    return MentorChatResponse(reply=TOOL_LIMIT_REPLY, **obs)


def chat_stream(
    user_id: int,
    message: str,
    db: Session,
    *,
    history: list[dict] | None = None,
    max_rounds: int = DEFAULT_MAX_ROUNDS,
    context_blocks: list[str] | None = None,
    conversation_summary: str | None = None,
) -> Iterator[tuple[str, dict]]:
    """Yields (event, payload): token | tool_start | tool_end | done | error."""
    client = make_client()
    messages = build_chat_messages(
        message,
        history=history,
        context_blocks=context_blocks,
        conversation_summary=conversation_summary,
    )
    metrics = TurnMetrics()
    model = settings.openai_model

    try:
        for _ in range(max_rounds):
            started = time.perf_counter()
            content_parts: list[str] = []
            tool_acc: dict[int, dict[str, str]] = {}
            error: Exception | None = None
            usage = None

            try:
                stream = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=TOOL_DEFINITIONS,
                    tool_choice="auto",
                    stream=True,
                    stream_options=STREAM_OPTIONS,
                )
                for chunk in stream:
                    chunk_usage = getattr(chunk, "usage", None)
                    if chunk_usage is not None:
                        usage = chunk_usage
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta.content:
                        content_parts.append(delta.content)
                        yield ("token", {"text": delta.content})
                    if delta.tool_calls:
                        _merge_tool_delta(tool_acc, delta.tool_calls)
            except Exception as exc:
                error = exc
                raise
            finally:
                lat = int((time.perf_counter() - started) * 1000)
                pt = getattr(usage, "prompt_tokens", None) if usage else None
                ct = getattr(usage, "completion_tokens", None) if usage else None
                metrics.add_usage(
                    model=model, prompt_tokens=pt, completion_tokens=ct, latency_ms=lat
                )
                _record_round(
                    user_id=user_id,
                    model=model,
                    messages=messages,
                    response={
                        "role": "assistant",
                        "content": "".join(content_parts) or None,
                        "tool_calls": [
                            {
                                "id": t["id"],
                                "function": {
                                    "name": t["name"],
                                    "arguments": t["arguments"],
                                },
                            }
                            for t in tool_acc.values()
                        ]
                        or None,
                    },
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    latency_ms=lat,
                    error=error,
                )

            if tool_acc:
                messages.append(_assistant_tool_message(content_parts, tool_acc))
                yield from _run_accumulated_tools(
                    tool_acc=tool_acc,
                    user_id=user_id,
                    db=db,
                    messages=messages,
                    metrics=metrics,
                )
                continue

            reply = "".join(content_parts).strip() or EMPTY_REPLY
            yield (
                "done",
                _done_payload(metrics, model=model, reply=reply, finish_reason="stop"),
            )
            return

        yield (
            "done",
            _done_payload(
                metrics,
                model=model,
                reply=TOOL_LIMIT_REPLY,
                finish_reason="tool_limit",
            ),
        )
    except Exception as exc:
        yield ("error", {"detail": str(exc)})
