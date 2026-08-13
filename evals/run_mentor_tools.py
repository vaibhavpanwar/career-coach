"""Eval — mentor first-round tool selection F1.

Calls chat.completions once with TOOL_DEFINITIONS; does not execute tools
(so no user/DB fixtures required).

Usage:
  PYTHONPATH=. uv run python evals/run_mentor_tools.py
  PYTHONPATH=. uv run python evals/run_mentor_tools.py --limit 5
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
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
    add_common_args,
    load_jsonl,
    provider_from_base_url,
    report_provider_lines,
    select_cases,
    write_results,
)

GOLDENS_PATH = ROOT / "goldens" / "mentor_tools.jsonl"


@dataclass
class RowResult:
    id: str
    expected: set[str]
    actual: set[str]
    ambiguous: bool
    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float
    latency_ms: int | None
    error: str | None = None
    notes: str = ""


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    if tp + fp + fn == 0:
        return 1.0, 1.0, 1.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (
        (2 * precision * recall / (precision + recall))
        if (precision + recall)
        else 0.0
    )
    return precision, recall, f1


def _run_one(case: dict) -> RowResult:
    case_id = case["id"]
    expected = set(case.get("expected_tools") or [])
    ambiguous = bool(case.get("ambiguous", False))
    notes = case.get("notes", "")
    client = make_client()
    model = settings.openai_model
    messages = build_chat_messages(case["question"])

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
    finally:
        usage = getattr(resp, "usage", None) if resp else None
        latency_ms = int((time.perf_counter() - started) * 1000)
        record_llm_call(
            feature=AiFeatures.MENTOR_CHAT,
            model=model,
            prompt_version=MENTOR_CHAT.version,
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
        return RowResult(
            id=case_id,
            expected=expected,
            actual=set(),
            ambiguous=ambiguous,
            tp=0,
            fp=0,
            fn=len(expected),
            precision=0.0,
            recall=0.0,
            f1=0.0,
            latency_ms=latency_ms,
            error=f"{type(error).__name__}: {error}",
            notes=notes,
        )

    assert resp is not None
    msg = resp.choices[0].message
    actual: set[str] = set()
    if msg.tool_calls:
        for call in msg.tool_calls:
            actual.add(call.function.name)

    tp = len(expected & actual)
    fp = len(actual - expected)
    fn = len(expected - actual)
    precision, recall, f1 = _prf(tp, fp, fn)
    return RowResult(
        id=case_id,
        expected=expected,
        actual=actual,
        ambiguous=ambiguous,
        tp=tp,
        fp=fp,
        fn=fn,
        precision=precision,
        recall=recall,
        f1=f1,
        latency_ms=latency_ms,
        notes=notes,
    )


def _report(rows: list[RowResult], *, model: str, base_url: str) -> str:
    scored = [r for r in rows if r.error is None and not r.ambiguous]
    tp = sum(r.tp for r in scored)
    fp = sum(r.fp for r in scored)
    fn = sum(r.fn for r in scored)
    micro_p, micro_r, micro_f1 = _prf(tp, fp, fn) if scored else (None, None, None)
    latencies = [r.latency_ms for r in rows if r.latency_ms is not None]
    p50 = sorted(latencies)[len(latencies) // 2] if latencies else None

    lines = [
        "# Mentor tools eval",
        "",
        f"- date: `{date.today().isoformat()}`",
        *report_provider_lines(model=model, base_url=base_url),
        f"- prompt_version: `{MENTOR_CHAT.version}`",
        f"- goldens: `evals/goldens/mentor_tools.jsonl`",
        f"- cases_run: `{len(rows)}`",
        f"- scored_non_ambiguous: `{len(scored)}`",
        (
            f"- micro_precision: `{micro_p:.3f}`"
            if micro_p is not None
            else "- micro_precision: `n/a`"
        ),
        (
            f"- micro_recall: `{micro_r:.3f}`"
            if micro_r is not None
            else "- micro_recall: `n/a`"
        ),
        (
            f"- micro_f1: `{micro_f1:.3f}`"
            if micro_f1 is not None
            else "- micro_f1: `n/a`"
        ),
        f"- p50_latency_ms: `{p50}`" if p50 is not None else "- p50_latency_ms: `n/a`",
        "- target: tool-selection F1 ≥ 0.80 (non-ambiguous)",
        "",
        "| id | ambiguous | expected | actual | f1 | notes |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r.error:
            lines.append(
                f"| {r.id} | {r.ambiguous} | {sorted(r.expected)} | ERROR |  | "
                f"{r.error.replace('|', '/')} |"
            )
            continue
        note = r.notes or ""
        lines.append(
            f"| {r.id} | {str(r.ambiguous).lower()} | {sorted(r.expected) or '[]'} | "
            f"{sorted(r.actual) or '[]'} | {r.f1:.2f} | {note.replace('|', '/')} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run mentor tool-selection eval")
    add_common_args(parser, default_goldens=GOLDENS_PATH)
    args = parser.parse_args()

    cases = select_cases(load_jsonl(args.goldens), ids=args.ids, limit=args.limit)
    model = settings.openai_model
    base_url = settings.openai_base_url
    platform = provider_from_base_url(base_url)
    print(
        f"platform={platform} model={model} "
        f"prompt_version={MENTOR_CHAT.version} cases={len(cases)}"
    )

    results: list[RowResult] = []
    for case in cases:
        print(f"  running {case['id']} ...", flush=True)
        results.append(_run_one(case))

    report = _report(results, model=model, base_url=base_url)
    write_results(
        "mentor_tools",
        model,
        report,
        no_write=args.no_write,
        platform=platform,
    )


if __name__ == "__main__":
    main()
