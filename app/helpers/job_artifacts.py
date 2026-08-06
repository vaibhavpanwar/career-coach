import hashlib
from datetime import datetime

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.user_job import UserJob
from app.models.user_skill import UserSkill

MIN_DESCRIPTION_CHARS = 200


def description_hash(description: str | None) -> str:
    text = (description or "").strip().encode("utf-8")
    return hashlib.sha256(text).hexdigest()


def artifact_fingerprint(
    *,
    career_memory_updated_at: datetime | None,
    job_description: str | None,
    prompt_version: str,
) -> str:
    """
    sha256(career_memory_updated_at + job_description_hash + prompt_version)
    Profile/memory change OR prompt bump → new fingerprint → cache miss.
    """
    mem_ts = (
        career_memory_updated_at.isoformat()
        if career_memory_updated_at is not None
        else "no-memory"
    )
    raw = f"{mem_ts}|{description_hash(job_description)}|{prompt_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_owned_job(job_id: int, user_id: int, db: Session) -> UserJob:
    job = db.scalar(
        select(UserJob).where(UserJob.id == job_id, UserJob.user_id == user_id)
    )
    if job is None:
        raise AppError(
            "Job not found",
            code="JOB_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return job


def assert_job_description_sufficient(job: UserJob) -> None:
    if len((job.description or "").strip()) < MIN_DESCRIPTION_CHARS:
        raise AppError(
            "Job description is too thin to evaluate confidently.",
            code="JOB_DESCRIPTION_INSUFFICIENT",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={"min_chars": MIN_DESCRIPTION_CHARS},
        )


def assert_proof_profile_ready(user_id: int, db: Session) -> None:
    count = db.scalar(
        select(func.count()).select_from(UserSkill).where(UserSkill.user_id == user_id)
    )
    if not count:
        raise AppError(
            "Proof Profile not ready — rebuild it before opening a Gap Report.",
            code="PROFILE_NOT_READY",
            status_code=status.HTTP_409_CONFLICT,
            details={"hint": "POST /proof-profile/rebuild"},
        )
