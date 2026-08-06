from dataclasses import dataclass
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.helpers.mentor_tools import (
    get_career_memory,
    get_github_readme,
    get_resume_intelligence,
    get_user_job,
)
from app.models.career_memory import CareerMemory
from app.models.github_repo import GithubRepo
from app.models.resume import Resume
from app.models.user_job import UserJob
from app.schemas.mentor import (
    ContextOptionItem,
    ContextOptionsResponse,
    ContextRef,
    ContextRefType,
    ContextTypeMeta,
)

MAX_CONTEXT_CHARS = 8000
TRUNCATION_MARKER = "\n...[truncated]"
MAX_OPTIONS_PER_TYPE = 30

# @-mention aliases → ContextRefType (UI types after @)
TRIGGER_ALIASES: dict[str, ContextRefType] = {
    "repo": ContextRefType.GITHUB_REPO,
    "github": ContextRefType.GITHUB_REPO,
    "job": ContextRefType.USER_JOB,
    "jobs": ContextRefType.USER_JOB,
    "resume": ContextRefType.RESUME,
    "career": ContextRefType.CAREER_MEMORY,
    "memory": ContextRefType.CAREER_MEMORY,
}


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


def _resolve_type_filter(
    type: ContextRefType | None,
    trigger: str | None,
) -> ContextRefType | None:
    if type is not None:
        return type
    if trigger:
        key = trigger.strip().lower().lstrip("@")
        return TRIGGER_ALIASES.get(key)
    return None


def _matches_q(q: str | None, *parts: str | None) -> bool:
    if not q:
        return True
    needle = q.strip().lower()
    if not needle:
        return True
    hay = " ".join(p for p in parts if p).lower()
    return needle in hay


def list_context_options(
    user_id: int,
    db: Session,
    *,
    type: ContextRefType | None = None,
    trigger: str | None = None,
    q: str | None = None,
    limit: int = MAX_OPTIONS_PER_TYPE,
) -> ContextOptionsResponse:
    """
    Autocomplete data for mentor @-mentions.

    UI flow:
      1) user types `@` → show `types` (repo / job / resume / career)
      2) user types `@repo` or `?trigger=repo` → show matching `options`
      3) pick → send ContextRef {type, id} on the next message
    """
    limit = max(1, min(limit, MAX_OPTIONS_PER_TYPE))
    type_filter = _resolve_type_filter(type, trigger)

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    resume_ready = bool(resume and resume.intelligence)

    memory = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    memory_ready = bool(memory and memory.memory)

    repo_count = int(
        db.scalar(
            select(func.count())
            .select_from(GithubRepo)
            .where(GithubRepo.user_id == user_id)
        )
        or 0
    )
    job_count = int(
        db.scalar(
            select(func.count()).select_from(UserJob).where(UserJob.user_id == user_id)
        )
        or 0
    )

    types = [
        ContextTypeMeta(
            type=ContextRefType.GITHUB_REPO,
            label="GitHub repo",
            trigger="repo",
            needs_id=True,
            available=repo_count > 0,
            count=repo_count,
        ),
        ContextTypeMeta(
            type=ContextRefType.USER_JOB,
            label="Saved job",
            trigger="job",
            needs_id=True,
            available=job_count > 0,
            count=job_count,
        ),
        ContextTypeMeta(
            type=ContextRefType.RESUME,
            label="Resume intelligence",
            trigger="resume",
            needs_id=False,
            available=resume_ready,
            count=1 if resume_ready else 0,
        ),
        ContextTypeMeta(
            type=ContextRefType.CAREER_MEMORY,
            label="Career memory",
            trigger="career",
            needs_id=False,
            available=memory_ready,
            count=1 if memory_ready else 0,
        ),
    ]

    # Only types step: no type/trigger yet and no search → just the menu
    if type_filter is None and not (q and q.strip()):
        return ContextOptionsResponse(types=types, options=[])

    options: list[ContextOptionItem] = []
    include = (
        {type_filter}
        if type_filter is not None
        else {
            ContextRefType.GITHUB_REPO,
            ContextRefType.USER_JOB,
            ContextRefType.RESUME,
            ContextRefType.CAREER_MEMORY,
        }
    )

    if ContextRefType.GITHUB_REPO in include:
        repos = db.scalars(
            select(GithubRepo)
            .where(GithubRepo.user_id == user_id)
            .order_by(
                GithubRepo.stars.desc(),
                GithubRepo.pushed_at.desc().nullslast(),
            )
            .limit(limit * 2)  # filter in Python after fetch for simple q match
        ).all()
        for r in repos:
            if not _matches_q(q, r.full_name, r.name, r.description, r.language):
                continue
            subtitle_parts = [p for p in (r.language, f"★{r.stars}") if p]
            options.append(
                ContextOptionItem(
                    type=ContextRefType.GITHUB_REPO,
                    id=r.id,
                    label=r.full_name,
                    subtitle=" · ".join(subtitle_parts) or None,
                )
            )
            if sum(1 for o in options if o.type == ContextRefType.GITHUB_REPO) >= limit:
                break

    if ContextRefType.USER_JOB in include:
        jobs = db.scalars(
            select(UserJob)
            .where(UserJob.user_id == user_id)
            .order_by(UserJob.updated_at.desc())
            .limit(limit * 2)
        ).all()
        for j in jobs:
            if not _matches_q(q, j.title, j.employer_name, j.location):
                continue
            subtitle = " · ".join(p for p in (j.employer_name, j.location) if p) or None
            options.append(
                ContextOptionItem(
                    type=ContextRefType.USER_JOB,
                    id=j.id,
                    label=j.title,
                    subtitle=subtitle,
                )
            )
            if sum(1 for o in options if o.type == ContextRefType.USER_JOB) >= limit:
                break

    if ContextRefType.RESUME in include and resume_ready:
        label = "Resume intelligence"
        filename = resume.original_filename if resume else None
        if _matches_q(q, label, filename, "resume"):
            options.append(
                ContextOptionItem(
                    type=ContextRefType.RESUME,
                    id=None,
                    label=label,
                    subtitle=filename,
                )
            )

    if ContextRefType.CAREER_MEMORY in include and memory_ready:
        label = "Career memory"
        if _matches_q(q, label, "career", "memory"):
            options.append(
                ContextOptionItem(
                    type=ContextRefType.CAREER_MEMORY,
                    id=None,
                    label=label,
                    subtitle="Skills, goals, strengths",
                )
            )

    # When filtering by type, still return full types meta for UI chrome
    return ContextOptionsResponse(types=types, options=options)
