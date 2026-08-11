"""Eval Day 3 — job match golden runner.

Loads evals/goldens/job_match.jsonl, calls the same evaluate helper as prod
(or mirrors thin-JD refusal), prints a markdown table, and writes results.

Usage:
  PYTHONPATH=. uv run python evals/run_job_match.py
  PYTHONPATH=. uv run python evals/run_job_match.py --limit 3
  PYTHONPATH=. uv run python evals/run_job_match.py --ids jm_01,jm_23
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.core.config import settings
from app.helpers.job_artifacts import MIN_DESCRIPTION_CHARS
from app.helpers.job_match import evaluate_job_match
from app.prompts.prompts import JOB_MATCH
from app.schemas.career_memory import CareerMemoryResponse
from evals._common import (
    provider_from_base_url,
    report_provider_lines,
    write_results,
)

ROOT = Path(__file__).resolve().parent
GOLDENS_PATH = ROOT / "goldens" / "job_match.jsonl"

# No real user for eval ledger rows (llm_calls.user_id is nullable).
EVAL_USER_ID = None


@dataclass
class RowResult:
    id: str
    difficulty: str
    expect_refuse: bool
    expected: int | None
    actual: int | None | str
    abs_error: float | None
    refused: bool
    error: str | None = None
    notes: str = ""


def _load_goldens(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid JSONL at {path}:{line_no}: {exc}") from exc
    return rows


def _is_thin_description(description: str | None) -> bool:
    return len((description or "").strip()) < MIN_DESCRIPTION_CHARS


def _run_one(case: dict) -> RowResult:
    case_id = case["id"]
    difficulty = case.get("difficulty", "")
    expect_refuse = bool(case.get("expect_refuse", False))
    expected = case.get("expected_match_score")
    notes = case.get("notes", "")
    job = case["job"]
    description = job.get("description")

    # Product path: thin JD refuses before LLM (assert_job_description_sufficient).
    if _is_thin_description(description):
        refused = True
        if expect_refuse:
            return RowResult(
                id=case_id,
                difficulty=difficulty,
                expect_refuse=True,
                expected=expected,
                actual="REFUSED",
                abs_error=None,
                refused=True,
                notes=notes,
            )
        return RowResult(
            id=case_id,
            difficulty=difficulty,
            expect_refuse=False,
            expected=expected,
            actual="REFUSED",
            abs_error=None,
            refused=True,
            error="unexpected_refuse",
            notes=notes,
        )

    if expect_refuse:
        # Golden says refuse, but description is long enough — label mismatch.
        return RowResult(
            id=case_id,
            difficulty=difficulty,
            expect_refuse=True,
            expected=expected,
            actual="NO_REFUSE",
            abs_error=None,
            refused=False,
            error="expected_refuse_but_jd_sufficient",
            notes=notes,
        )

    memory = CareerMemoryResponse.model_validate(case["career_memory"])
    try:
        result = evaluate_job_match(
            memory,
            EVAL_USER_ID,
            title=job.get("title") or "",
            description=description,
            employer_name=job.get("employer_name"),
            location=job.get("location"),
        )
    except Exception as exc:  # noqa: BLE001 — surface per-row for eval table
        return RowResult(
            id=case_id,
            difficulty=difficulty,
            expect_refuse=False,
            expected=expected,
            actual="ERROR",
            abs_error=None,
            refused=False,
            error=f"{type(exc).__name__}: {exc}",
            notes=notes,
        )

    actual = int(result.match_score)
    abs_error = abs(actual - int(expected)) if expected is not None else None
    return RowResult(
        id=case_id,
        difficulty=difficulty,
        expect_refuse=False,
        expected=expected,
        actual=actual,
        abs_error=float(abs_error) if abs_error is not None else None,
        refused=False,
        notes=notes,
    )


def _markdown_report(
    rows: list[RowResult],
    *,
    model: str,
    base_url: str,
    prompt_version: str,
) -> str:
    scored = [r for r in rows if r.abs_error is not None]
    mae = (sum(r.abs_error for r in scored) / len(scored)) if scored else None

    refuse_rows = [r for r in rows if r.expect_refuse]
    refuse_ok = sum(1 for r in refuse_rows if r.refused and r.error is None)
    refuse_n = len(refuse_rows)

    lines = [
        "# Job match eval",
        "",
        f"- date: `{date.today().isoformat()}`",
        *report_provider_lines(model=model, base_url=base_url),
        f"- prompt_version: `{prompt_version}`",
        f"- goldens: `{GOLDENS_PATH.relative_to(ROOT.parent)}`",
        f"- cases_run: `{len(rows)}`",
        f"- scored_cases: `{len(scored)}`",
        f"- MAE: `{mae:.2f}`" if mae is not None else "- MAE: `n/a` (no scored cases)",
        (
            f"- refuse_accuracy: `{refuse_ok}/{refuse_n}`"
            if refuse_n
            else "- refuse_accuracy: `n/a`"
        ),
        f"- target_MAE: `< 12`",
        "",
        "| id | difficulty | expected | actual | abs_error | notes |",
        "|---|---|---|---|---|---|",
    ]

    for r in rows:
        expected = "null" if r.expected is None else str(r.expected)
        actual = str(r.actual)
        abs_error = "" if r.abs_error is None else f"{r.abs_error:.0f}"
        note = r.error or r.notes
        note = note.replace("|", "/")
        lines.append(
            f"| {r.id} | {r.difficulty} | {expected} | {actual} | {abs_error} | {note} |"
        )

    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run job match eval suite")
    parser.add_argument(
        "--goldens",
        type=Path,
        default=GOLDENS_PATH,
        help="Path to job_match.jsonl",
    )
    parser.add_argument("--limit", type=int, default=None, help="Max cases to run")
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Comma-separated case ids (e.g. jm_01,jm_23)",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Print only; do not write results file",
    )
    args = parser.parse_args()

    cases = _load_goldens(args.goldens)
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        cases = [c for c in cases if c.get("id") in wanted]
        missing = wanted - {c.get("id") for c in cases}
        if missing:
            raise SystemExit(f"Unknown ids: {sorted(missing)}")
    if args.limit is not None:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("No cases selected")

    model = settings.openai_model
    base_url = settings.openai_base_url
    prompt_version = JOB_MATCH.version
    platform = provider_from_base_url(base_url)

    print(
        f"platform={platform} model={model} prompt_version={prompt_version} "
        f"cases={len(cases)}"
    )
    results: list[RowResult] = []
    for case in cases:
        print(f"  running {case['id']} ...", flush=True)
        results.append(_run_one(case))

    report = _markdown_report(
        results,
        model=model,
        base_url=base_url,
        prompt_version=prompt_version,
    )
    write_results(
        "job_match",
        model,
        report,
        no_write=args.no_write,
        platform=platform,
    )


if __name__ == "__main__":
    main()
