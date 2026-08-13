"""Eval Day 9 — mentor attachments-only vs tools-only (Groq).

Same 5 questions, two modes:
  tools_only:       no attached context, tool_choice=auto
  attachments_only: synthetic career_memory attached, tool_choice=none

Does not execute tools (first round only). Records latency, tokens, tool names.

Usage:
  PYTHONPATH=. uv run python evals/run_mentor_context_modes.py
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from app.core.config import settings
from app.core.constants import AiFeatures
from app.helpers.mentor_chat import build_chat_messages, make_client
from app.helpers.mentor_tools import TOOL_DEFINITIONS
from app.prompts.prompts import MENTOR_CHAT
from app.services.llm_ledger import record_llm_call
from evals._common import (
    ROOT,
    provider_from_base_url,
    report_provider_lines,
    write_results,
)

# Fixed Day-9 set (memory / multi-domain / no-tool advice).
QUESTIONS: list[dict] = [
    {
        "id": "cx_01",
        "question": "What are my strongest skills according to my career memory?",
        "needs_memory": True,
    },
    {
        "id": "cx_02",
        "question": "Based on my career memory, which roles look closest for me?",
        "needs_memory": True,
    },
    {
        "id": "cx_03",
        "question": "Compare my strengths and growth areas — any gaps?",
        "needs_memory": True,
    },
    {
        "id": "cx_04",
        "question": "Using my career memory, what proof do I have for backend skills?",
        "needs_memory": True,
    },
    {
        "id": "cx_05",
        "question": "How should I prepare for a generic behavioral interview?",
        "needs_memory": False,
    },
]

# Synthetic attachment (no DB / PII).
ATTACHED_MEMORY = {
    "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "strengths": ["API design", "backend ownership"],
    "weaknesses": ["mobile"],
    "goals": ["senior backend"],
    "recommended_roles": ["Backend Engineer"],
    "growth_areas": ["system design"],
    "summary": "3 years Python/FastAPI backend with Postgres and Docker.",
}

MEMORY_MARKERS = ["Python", "FastAPI", "PostgreSQL", "Docker", "backend"]


@dataclass
class ModeResult:
    id: str
    mode: str
    latency_ms: int
    tokens_in: int | None
    tokens_out: int | None
    tools: list[str] = field(default_factory=list)
    reply_preview: str = ""
    memory_hits: int = 0
    error: str | None = None


def _attached_blocks() -> list[str]:
    body = json.dumps(ATTACHED_MEMORY, ensure_ascii=False, indent=2)
    return [f"[career_memory]\n{body}"]


def _run_one(*, case: dict, mode: str) -> ModeResult:
    client = make_client()
    model = settings.openai_model
    context_blocks = _attached_blocks() if mode == "attachments_only" else None
    messages = build_chat_messages(case["question"], context_blocks=context_blocks)

    kwargs: dict = {
        "model": model,
        "messages": messages,
    }
    if mode == "tools_only":
        kwargs["tools"] = TOOL_DEFINITIONS
        kwargs["tool_choice"] = "auto"
    # attachments_only: no tools param — answer from Attached context only

    started = time.perf_counter()
    resp = None
    error: Exception | None = None
    try:
        resp = client.chat.completions.create(**kwargs)
    except Exception as exc:
        error = exc
    finally:
        usage = getattr(resp, "usage", None) if resp else None
        latency_ms = int((time.perf_counter() - started) * 1000)
        record_llm_call(
            feature=AiFeatures.MENTOR_CHAT,
            model=model,
            prompt_version=f"{MENTOR_CHAT.version}+day9_{mode}",
            user_id=None,
            messages=messages,
            response=(
                resp.choices[0].message.model_dump(exclude_none=True) if resp else None
            ),
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            latency_ms=latency_ms,
            error=error,
        )

    if error is not None:
        return ModeResult(
            id=case["id"],
            mode=mode,
            latency_ms=latency_ms,
            tokens_in=None,
            tokens_out=None,
            error=f"{type(error).__name__}: {error}",
        )

    assert resp is not None
    msg = resp.choices[0].message
    tools: list[str] = []
    if msg.tool_calls:
        tools = [c.function.name for c in msg.tool_calls]
    reply = (msg.content or "").strip()
    hits = sum(1 for m in MEMORY_MARKERS if m.lower() in reply.lower())
    usage = resp.usage
    return ModeResult(
        id=case["id"],
        mode=mode,
        latency_ms=latency_ms,
        tokens_in=getattr(usage, "prompt_tokens", None),
        tokens_out=getattr(usage, "completion_tokens", None),
        tools=tools,
        reply_preview=reply[:160].replace("\n", " "),
        memory_hits=hits,
    )


def _report(rows: list[ModeResult], *, model: str, base_url: str) -> str:
    tools_rows = [r for r in rows if r.mode == "tools_only" and r.error is None]
    att_rows = [r for r in rows if r.mode == "attachments_only" and r.error is None]

    def avg_lat(rs: list[ModeResult]) -> float | None:
        return sum(r.latency_ms for r in rs) / len(rs) if rs else None

    def sum_tok(rs: list[ModeResult], field: str) -> int | None:
        vals = [getattr(r, field) for r in rs if getattr(r, field) is not None]
        return sum(vals) if vals else None

    t_lat, a_lat = avg_lat(tools_rows), avg_lat(att_rows)
    t_in, a_in = sum_tok(tools_rows, "tokens_in"), sum_tok(att_rows, "tokens_in")
    t_hits = sum(r.memory_hits for r in tools_rows)
    a_hits = sum(r.memory_hits for r in att_rows)
    t_tool_calls = sum(len(r.tools) for r in tools_rows)

    # Simple winner heuristic (Day 9): lower latency + tokens when memory_hits comparable.
    if att_rows and tools_rows:
        if a_hits >= t_hits and (a_lat or 0) <= (t_lat or 0) * 1.15:
            winner = (
                "attachments_only wins when the needed facts are already attached: "
                f"similar/better memory marker hits ({a_hits} vs {t_hits}), "
                f"avg latency {a_lat:.0f}ms vs {t_lat:.0f}ms, and no tool round."
            )
        elif t_hits > a_hits:
            winner = (
                "tools_only wins when the model must fetch live user data: "
                f"more memory markers in replies ({t_hits} vs {a_hits}) "
                f"via tool selection ({t_tool_calls} calls)."
            )
        else:
            winner = (
                "Mixed: tools_only spent tool calls / tokens to fetch; "
                "attachments_only answered from injected JSON with lower tool overhead. "
                "Prefer attachments when UI already resolved @-mentions; keep tools for open questions."
            )
    else:
        winner = "Incomplete run — see errors in table."

    lines = [
        "# Mentor context modes (Day 9)",
        "",
        f"- date: `{date.today().isoformat()}`",
        *report_provider_lines(model=model, base_url=base_url),
        f"- prompt_version: `{MENTOR_CHAT.version}`",
        f"- cases: `{len(QUESTIONS)}` × 2 modes",
        f"- tools_only avg_latency_ms: `{t_lat:.0f}`" if t_lat is not None else "- tools_only avg_latency_ms: `n/a`",
        f"- attachments_only avg_latency_ms: `{a_lat:.0f}`" if a_lat is not None else "- attachments_only avg_latency_ms: `n/a`",
        f"- tools_only tokens_in_sum: `{t_in}`" if t_in is not None else "- tools_only tokens_in_sum: `n/a`",
        f"- attachments_only tokens_in_sum: `{a_in}`" if a_in is not None else "- attachments_only tokens_in_sum: `n/a`",
        f"- tools_only memory_marker_hits: `{t_hits}`",
        f"- attachments_only memory_marker_hits: `{a_hits}`",
        f"- tools_only tool_calls: `{t_tool_calls}`",
        "",
        "## Winner",
        "",
        winner,
        "",
        "| id | mode | latency_ms | tokens_in | tokens_out | tools | memory_hits | preview / error |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r.error:
            lines.append(
                f"| {r.id} | {r.mode} | {r.latency_ms} |  |  |  |  | {r.error.replace('|', '/')} |"
            )
            continue
        tools = ",".join(r.tools) if r.tools else "—"
        preview = (r.reply_preview or "—").replace("|", "/")
        lines.append(
            f"| {r.id} | {r.mode} | {r.latency_ms} | {r.tokens_in} | {r.tokens_out} | "
            f"{tools} | {r.memory_hits} | {preview} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Day 9 mentor context modes")
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()

    model = settings.openai_model
    base_url = settings.openai_base_url
    platform = provider_from_base_url(base_url)
    print(f"platform={platform} model={model} day9 cases={len(QUESTIONS)}×2")

    results: list[ModeResult] = []
    for case in QUESTIONS:
        for mode in ("tools_only", "attachments_only"):
            print(f"  {case['id']} {mode} ...", flush=True)
            results.append(_run_one(case=case, mode=mode))

    report = _report(results, model=model, base_url=base_url)
    write_results(
        "mentor_context_modes",
        model,
        report,
        no_write=args.no_write,
        platform=platform,
    )


if __name__ == "__main__":
    main()
