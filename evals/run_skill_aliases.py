"""Eval — skill alias resolution accuracy (DB / seed, no LLM).

Usage:
  PYTHONPATH=. uv run python evals/run_skill_aliases.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.database.session import SessionLocal
from app.helpers.skill_resolve import resolve_alias
from evals._common import ROOT, add_common_args, load_jsonl, select_cases, write_results

GOLDENS_PATH = ROOT / "goldens" / "skill_aliases.jsonl"


@dataclass
class RowResult:
    id: str
    raw: str
    expected_slug: str
    actual_slug: str | None
    ok: bool
    notes: str = ""


def _run_one(case: dict, db) -> RowResult:
    raw = case["raw"]
    expected = case["expected_slug"]
    skill = resolve_alias(db, raw)
    actual = skill.slug if skill else None
    return RowResult(
        id=case["id"],
        raw=raw,
        expected_slug=expected,
        actual_slug=actual,
        ok=actual == expected,
        notes=case.get("notes", ""),
    )


def _report(rows: list[RowResult]) -> str:
    ok_n = sum(1 for r in rows if r.ok)
    acc = ok_n / len(rows) if rows else 0.0
    lines = [
        "# Skill aliases eval",
        "",
        f"- date: `{date.today().isoformat()}`",
        f"- model: `n/a (deterministic resolve_alias)`",
        f"- goldens: `evals/goldens/skill_aliases.jsonl`",
        f"- cases_run: `{len(rows)}`",
        f"- accuracy: `{acc:.3f}` ({ok_n}/{len(rows)})",
        "- target: accuracy ≥ 0.95",
        "",
        "| id | raw | expected_slug | actual_slug | ok | notes |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r.id} | `{r.raw}` | {r.expected_slug} | {r.actual_slug or '—'} | "
            f"{'yes' if r.ok else 'NO'} | {(r.notes or '').replace('|', '/')} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run skill alias eval suite")
    add_common_args(parser, default_goldens=GOLDENS_PATH)
    args = parser.parse_args()

    cases = select_cases(load_jsonl(args.goldens), ids=args.ids, limit=args.limit)
    print(f"suite=skill_aliases cases={len(cases)}")

    results: list[RowResult] = []
    with SessionLocal() as db:
        for case in cases:
            print(f"  running {case['id']} ...", flush=True)
            results.append(_run_one(case, db))

    report = _report(results)
    write_results("skill_aliases", "deterministic", report, no_write=args.no_write)


if __name__ == "__main__":
    main()
