from dataclasses import dataclass
import json

from sqlalchemy.orm import Session

from app.helpers.mentor_tools import (
    get_career_memory,
    get_github_readme,
    get_resume_intelligence,
    get_user_job,
)
from app.schemas.mentor import ContextRef, ContextRefType

MAX_CONTEXT_CHARS = 8000
TRUNCATION_MARKER = "\n...[truncated]"


@dataclass
class ResolvedContext:
    refs_used: list[dict]  # what to store on message.attachments
    blocks: list[str]  # text chunks to inject into prompt
    dropped: list[str]  # human-readable reasons


def resolve_context_refs(
    refs: list[ContextRef],
    *,
    user_id: int,
    db: Session,
) -> ResolvedContext:
    refs_used: list[dict] = []
    blocks: list[str] = []
    dropped: list[str] = []
    used_chars = 0

    for ref in refs:
        ref_type = ref.type
        ref_id = ref.id

        if (
            ref_type in (ContextRefType.USER_JOB, ContextRefType.GITHUB_REPO)
            and ref_id is None
        ):
            dropped.append(f"{ref_type}: id is required")
            continue

        if ref_type == ContextRefType.USER_JOB:
            payload = get_user_job(user_id, db, int(ref_id))
            label = f"user_job id={ref_id}"
        elif ref_type == ContextRefType.GITHUB_REPO:
            payload = get_github_readme(user_id, db, int(ref_id))
            label = f"github_repo id={ref_id}"
        elif ref_type == ContextRefType.RESUME:
            payload = get_resume_intelligence(user_id, db)
            label = "resume"
        elif ref_type == ContextRefType.CAREER_MEMORY:
            payload = get_career_memory(user_id, db)
            label = "career_memory"
        else:
            dropped.append(f"{ref_type}: unsupported type")
            continue

        if isinstance(payload, dict) and "error" in payload:
            dropped.append(f"{label}: {payload['error']}")
            continue

        body = json.dumps(payload, default=str)
        chunk = f"### Attached {label}\n{body}"

        remaining = MAX_CONTEXT_CHARS - used_chars
        if remaining <= 0:
            dropped.append(f"{label}: skipped (context budget exhausted)")
            continue

        if len(chunk) > remaining:
            keep = max(0, remaining - len(TRUNCATION_MARKER))
            chunk = chunk[:keep] + TRUNCATION_MARKER
            dropped.append(f"{label}: truncated to fit {MAX_CONTEXT_CHARS} char budget")

        blocks.append(chunk)
        used_chars += len(chunk)
        refs_used.append({"type": ref_type.value, "id": ref_id})

    return ResolvedContext(refs_used=refs_used, blocks=blocks, dropped=dropped)
