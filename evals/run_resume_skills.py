"""Eval — resume skill extraction runner (precision / recall).

Usage:
  PYTHONPATH=. uv run python evals/run_resume_skills.py
  PYTHONPATH=. uv run python evals/run_resume_skills.py --limit 2
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.core.config import settings
from app.core.constants import AiFeatures
from app.helpers.ai import extract_structured
from app.prompts.prompts import RESUME_EXTRACT, resume_extract_user
from app.schemas.resume_ai import ResumeIntelligence
from evals._common import (
    ROOT,
    add_common_args,
    load_jsonl,
    norm_skill,
    provider_from_base_url,
    report_provider_lines,
    select_cases,
    write_results,
)

GOLDENS_PATH = ROOT / "goldens" / "resume_skills.jsonl"


@dataclass
class RowResult:
    id: str
    expected: set[str]
    actual: set[str]
    tp: int
    fp: int
    fn: int
    precision: float | None
    recall: float | None
    latency_ms: int | None
    error: str | None = None
    notes: str = ""


def _prf(tp: int, fp: int, fn: int) -> tuple[float | None, float | None]:
    precision = tp / (tp + fp) if (tp + fp) else (1.0 if fn == 0 else 0.0)
    recall = tp / (tp + fn) if (tp + fn) else (1.0 if fp == 0 else 0.0)
    return precision, recall


def _run_one(case: dict) -> RowResult:
    case_id = case["id"]
    notes = case.get("notes", "")
    expected = {norm_skill(s) for s in case.get("expected_skills") or [] if s}
    started = time.perf_counter()
    try:
        intel = extract_structured(
            messages=[
                {"role": "system", "content": RESUME_EXTRACT.system},
                {
                    "role": "user",
                    "content": resume_extract_user(case["resume_text"]),
                },
            ],
            response_model=ResumeIntelligence,
            feature=AiFeatures.RESUME_EXTRACT,
            prompt_version=RESUME_EXTRACT.version,
            user_id=None,
        )
    except Exception as exc:  # noqa: BLE001
        return RowResult(
            id=case_id,
            expected=expected,
            actual=set(),
            tp=0,
            fp=0,
            fn=len(expected),
            precision=None,
            recall=None,
            latency_ms=int((time.perf_counter() - started) * 1000),
            error=f"{type(exc).__name__}: {exc}",
            notes=notes,
        )

    latency_ms = int((time.perf_counter() - started) * 1000)
    actual = {norm_skill(s.name) for s in (intel.skills or []) if s.name}
    tp = len(expected & actual)
    fp = len(actual - expected)
    fn = len(expected - actual)
    precision, recall = _prf(tp, fp, fn)
    return RowResult(
        id=case_id,
        expected=expected,
        actual=actual,
        tp=tp,
        fp=fp,
        fn=fn,
        precision=precision,
        recall=recall,
        latency_ms=latency_ms,
        notes=notes,
    )


def _report(rows: list[RowResult], *, model: str, base_url: str) -> str:
    ok = [r for r in rows if r.error is None]
    tp = sum(r.tp for r in ok)
    fp = sum(r.fp for r in ok)
    fn = sum(r.fn for r in ok)
    micro_p, micro_r = _prf(tp, fp, fn)
    f1 = (
        (2 * micro_p * micro_r / (micro_p + micro_r))
        if micro_p is not None and micro_r is not None and (micro_p + micro_r)
        else None
    )
    latencies = [r.latency_ms for r in rows if r.latency_ms is not None]
    p50 = sorted(latencies)[len(latencies) // 2] if latencies else None

    lines = [
        "# Resume skills eval",
        "",
        f"- date: `{date.today().isoformat()}`",
        *report_provider_lines(model=model, base_url=base_url),
        f"- prompt_version: `{RESUME_EXTRACT.version}`",
        f"- goldens: `evals/goldens/resume_skills.jsonl`",
        f"- cases_run: `{len(rows)}`",
        f"- ok_cases: `{len(ok)}`",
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
        f"- micro_f1: `{f1:.3f}`" if f1 is not None else "- micro_f1: `n/a`",
        f"- p50_latency_ms: `{p50}`" if p50 is not None else "- p50_latency_ms: `n/a`",
        "- targets: precision ≥ 0.85, recall ≥ 0.90",
        "",
        "| id | precision | recall | tp | fp | fn | missing | extra | notes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r.error:
            lines.append(
                f"| {r.id} |  |  |  |  |  |  |  | {r.error.replace('|', '/')} |"
            )
            continue
        missing = ", ".join(sorted(r.expected - r.actual)) or "—"
        extra = ", ".join(sorted(r.actual - r.expected)) or "—"
        lines.append(
            f"| {r.id} | {r.precision:.2f} | {r.recall:.2f} | {r.tp} | {r.fp} | "
            f"{r.fn} | {missing} | {extra} | {(r.notes or '').replace('|', '/')} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run resume skills eval suite")
    add_common_args(parser, default_goldens=GOLDENS_PATH)
    args = parser.parse_args()

    cases = select_cases(load_jsonl(args.goldens), ids=args.ids, limit=args.limit)
    model = settings.openai_model
    base_url = settings.openai_base_url
    platform = provider_from_base_url(base_url)
    print(
        f"platform={platform} model={model} "
        f"prompt_version={RESUME_EXTRACT.version} cases={len(cases)}"
    )

    results: list[RowResult] = []
    for case in cases:
        print(f"  running {case['id']} ...", flush=True)
        results.append(_run_one(case))

    report = _report(results, model=model, base_url=base_url)
    write_results(
        "resume_skills",
        model,
        report,
        no_write=args.no_write,
        platform=platform,
    )


if __name__ == "__main__":
    main()
