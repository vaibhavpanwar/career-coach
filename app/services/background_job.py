from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.database.session import SessionLocal
from app.models import BackgroundJob
from app.models.background_job import BGJobStatus
from app.schemas.background_job import BackgroundJobResponse


KIND_GITHUB_SYNC = "github_sync"
KIND_PROOF_PROFILE_REBUILD = "proof_profile_rebuild"
KIND_RESUME_ANALYZE = "resume_analyze"

_ACTIVE = (BGJobStatus.QUEUED, BGJobStatus.RUNNING)


def create_job(db: Session, *, user_id: int, kind: str) -> BackgroundJob:
    job = BackgroundJob(
        user_id=user_id,
        kind=kind,
        status=BGJobStatus.QUEUED,
        progress_current=0,
        attempts=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def find_active_job(
    db: Session, *, user_id: int, kind: str
) -> BackgroundJob | None:
    return db.scalar(
        select(BackgroundJob)
        .where(
            BackgroundJob.user_id == user_id,
            BackgroundJob.kind == kind,
            BackgroundJob.status.in_(_ACTIVE),
        )
        .order_by(BackgroundJob.created_at.desc())
    )


def start_job(
    db: Session,
    *,
    user_id: int,
    kind: str,
    enqueue: Callable[..., None],
) -> BackgroundJob:
    """Reuse an in-flight job, or create + enqueue a new one."""
    active = find_active_job(db, user_id=user_id, kind=kind)
    if active is not None:
        return active

    job = create_job(db, user_id=user_id, kind=kind)
    try:
        enqueue(job_id=job.id, user_id=user_id)
    except AppError as exc:
        mark_failed(
            db,
            job,
            error={"code": exc.code, "message": exc.message},
        )
        raise
    return job


def get_jobs(db: Session, *, user_id: int) -> list[BackgroundJobResponse]:
    jobs = db.scalars(
        select(BackgroundJob)
        .where(BackgroundJob.user_id == user_id)
        .order_by(BackgroundJob.created_at.desc())
    ).all()
    return [BackgroundJobResponse.model_validate(j) for j in jobs]


def get_job(db: Session, *, user_id: int, job_id: int) -> BackgroundJobResponse:
    job = db.scalar(
        select(BackgroundJob).where(
            BackgroundJob.user_id == user_id,
            BackgroundJob.id == job_id,
        )
    )
    if job is None:
        raise AppError(
            "Job not found",
            code="JOB_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return BackgroundJobResponse.model_validate(job)


def mark_running(db: Session, job: BackgroundJob) -> BackgroundJob:
    job.status = BGJobStatus.RUNNING
    job.started_at = datetime.now(timezone.utc)
    job.attempts += 1
    db.commit()
    db.refresh(job)
    return job


def set_progress(
    db: Session,
    job: BackgroundJob,
    *,
    current: int,
    total: int | None = None,
) -> BackgroundJob:
    job.progress_current = current
    if total is not None:
        job.progress_total = total
    db.commit()
    db.refresh(job)
    return job


def update_job_progress(
    job_id: int, *, current: int, total: int | None = None
) -> None:
    """Own short session — safe to call mid-sync without committing sync work."""
    db = SessionLocal()
    try:
        job = db.get(BackgroundJob, job_id)
        if job is None:
            return
        job.progress_current = current
        if total is not None:
            job.progress_total = total
        db.commit()
    finally:
        db.close()


def mark_succeeded(
    db: Session,
    job: BackgroundJob,
    *,
    result: dict[str, Any] | None = None,
) -> BackgroundJob:
    job.status = BGJobStatus.SUCCEEDED
    job.finished_at = datetime.now(timezone.utc)
    job.result = result
    db.commit()
    db.refresh(job)
    return job


def mark_failed(
    db: Session,
    job: BackgroundJob,
    *,
    error: dict[str, Any],
) -> BackgroundJob:
    job.status = BGJobStatus.FAILED
    job.finished_at = datetime.now(timezone.utc)
    job.error = error
    db.commit()
    db.refresh(job)
    return job
