"""Shared helpers for eval harness scripts."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"


def load_jsonl(path: Path) -> list[dict]:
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


def safe_model_slug(model: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", model).strip("_") or "model"


def provider_from_base_url(base_url: str) -> str:
    """Map OpenAI-compatible base URL → short platform label for reports."""
    host = (urlparse(base_url).hostname or "").lower()
    if "openrouter.ai" in host:
        return "openrouter"
    if "api.groq.com" in host:
        return "groq"
    if "generativelanguage.googleapis.com" in host:
        return "google_ai_studio"
    if host in {"localhost", "127.0.0.1"} or host.endswith(".local"):
        return "ollama_local"
    if host:
        return host.replace(".", "_")
    return "unknown"


def report_provider_lines(*, model: str, base_url: str) -> list[str]:
    platform = provider_from_base_url(base_url)
    return [
        f"- platform: `{platform}`",
        f"- base_url: `{base_url}`",
        f"- model: `{model}`",
    ]


def add_common_args(parser: argparse.ArgumentParser, *, default_goldens: Path) -> None:
    parser.add_argument("--goldens", type=Path, default=default_goldens)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Comma-separated case ids",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Print only; do not write results file",
    )


def select_cases(cases: list[dict], *, ids: str | None, limit: int | None) -> list[dict]:
    selected = cases
    if ids:
        wanted = {x.strip() for x in ids.split(",") if x.strip()}
        selected = [c for c in selected if c.get("id") in wanted]
        missing = wanted - {c.get("id") for c in selected}
        if missing:
            raise SystemExit(f"Unknown ids: {sorted(missing)}")
    if limit is not None:
        selected = selected[:limit]
    if not selected:
        raise SystemExit("No cases selected")
    return selected


def write_results(
    suite: str,
    model: str,
    report: str,
    *,
    no_write: bool,
    platform: str | None = None,
) -> Path | None:
    print()
    print(report)
    if no_write:
        return None
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    parts = [suite]
    if platform:
        parts.append(safe_model_slug(platform))
    parts.append(safe_model_slug(model))
    parts.append(date.today().isoformat())
    out = RESULTS_DIR / ("-".join(parts) + ".md")
    out.write_text(report, encoding="utf-8")
    print(f"wrote {out}")
    return out


def norm_skill(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().casefold())
