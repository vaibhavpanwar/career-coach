"""Extract skill signals from resume intelligence (work-ex + projects)."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.helpers.skill_resolve import resolve_alias

_SKIP = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "for",
    "to",
    "of",
    "in",
    "on",
    "with",
    "is",
    "are",
    "as",
    "by",
    "from",
    "at",
    "it",
    "this",
    "that",
    "app",
    "apps",
    "api",
    "web",
    "code",
    "project",
    "tool",
    "tools",
    "simple",
    "mini",
    "demo",
    "test",
    "my",
    "using",
    "based",
    "worked",
    "working",
    "developed",
    "built",
    "created",
    "managed",
    "team",
    "teams",
    "company",
    "client",
    "clients",
    "years",
    "year",
    "c",
    "r",
    "go",
    "ai",
    "ml",
    "os",
    "ci",
    "cd",
    "ui",
    "ux",
}


def _tokens_from_text(text: str) -> set[str]:
    text = text.strip().lower()
    if not text:
        return set()
    tokens = set(re.findall(r"[a-z0-9][a-z0-9.+#/-]*", text))
    words = re.findall(r"[a-z0-9.+#/-]+", text)
    for i in range(len(words) - 1):
        tokens.add(f"{words[i]} {words[i + 1]}")
    return tokens


def extract_career_skill_evidence(
    db: Session,
    intelligence: dict[str, Any] | None,
) -> dict[int, list[dict[str, Any]]]:
    """
    Returns skill_id -> list of evidence dicts
    (source: resume_experience | resume_project).
    """
    if not intelligence:
        return {}

    out: dict[int, list[dict[str, Any]]] = {}

    def _add(skill_id: int, entry: dict[str, Any]) -> None:
        out.setdefault(skill_id, []).append(entry)

    for exp in intelligence.get("experience") or []:
        if not isinstance(exp, dict):
            continue
        company = exp.get("company")
        title = exp.get("title")
        for bullet in exp.get("bullets") or []:
            if not isinstance(bullet, str):
                continue
            for token in _tokens_from_text(bullet):
                if token in _SKIP:
                    continue
                if len(token) < 3 and token not in {"c++", "c#"}:
                    continue
                skill = resolve_alias(db, token)
                if not skill:
                    continue
                _add(
                    skill.id,
                    {
                        "source": "resume_experience",
                        "weight": 0.500,
                        "detail": {
                            "matched": token,
                            "company": company,
                            "title": title,
                            "bullet": bullet[:240],
                        },
                    },
                )

    for proj in intelligence.get("projects") or []:
        if not isinstance(proj, dict):
            continue
        name = proj.get("name")
        for tech in proj.get("technologies") or []:
            if not tech or not str(tech).strip():
                continue
            raw = str(tech).strip()
            skill = resolve_alias(db, raw)
            if not skill:
                continue
            _add(
                skill.id,
                {
                    "source": "resume_project",
                    "weight": 0.600,
                    "detail": {
                        "matched": raw.lower(),
                        "project": name,
                    },
                },
            )

    for skill_id, rows in list(out.items()):
        seen: set[tuple[str, str]] = set()
        unique: list[dict[str, Any]] = []
        for row in rows:
            matched = str((row.get("detail") or {}).get("matched") or "")
            key = (row["source"], matched)
            if key in seen:
                continue
            seen.add(key)
            unique.append(row)
        out[skill_id] = unique

    return out
