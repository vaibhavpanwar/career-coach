from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.redis import get_redis_settings
from app.database.session import SessionLocal
from app.models import BackgroundJob
from app.services.background_job import (
    mark_failed,
    mark_running,
    mark_succeeded,
    update_job_progress,
)
from app.services.github_repo import sync_repos
from app.services.proof_profile import rebuild_proof_profile
from app.services.resume import analyze_resume


def _load_job(db: Session, job_id: int, user_id: int) -> BackgroundJob | None:
    return db.scalar(
        select(BackgroundJob).where(
            BackgroundJob.id == job_id,
            BackgroundJob.user_id == user_id,
        )
    )


def _run_job(
    job_id: int,
    user_id: int,
    *,
    work: Callable[[Session], dict],
    error_code: str,
) -> str:
    db = SessionLocal()
    try:
        job = _load_job(db, job_id, user_id)
        if job is None:
            return "missing"

        mark_running(db, job)

        try:
            result = work(db)
        except Exception as exc:
            mark_failed(
                db,
                job,
                error={"code": error_code, "message": str(exc)},
            )
            raise

        mark_succeeded(db, job, result=result)
        return "ok"
    finally:
        db.close()


async def github_sync(ctx, job_id: int, user_id: int) -> str:
    def work(db):
        return sync_repos(
            user_id=user_id,
            db=db,
            on_progress=lambda current, total: update_job_progress(
                job_id, current=current, total=total
            ),
        )

    return _run_job(
        job_id,
        user_id,
        work=work,
        error_code="GITHUB_SYNC_FAILED",
    )


async def proof_profile_rebuild(ctx, job_id: int, user_id: int) -> str:
    def work(db):
        return rebuild_proof_profile(user_id=user_id, db=db)

    return _run_job(
        job_id,
        user_id,
        work=work,
        error_code="PROOF_PROFILE_REBUILD_FAILED",
    )


async def resume_analyze(ctx, job_id: int, user_id: int, force: bool = False) -> str:
    def work(db):
        return analyze_resume(user_id=user_id, force=bool(force), db=db)

    return _run_job(
        job_id,
        user_id,
        work=work,
        error_code="RESUME_ANALYZE_FAILED",
    )


class WorkerSettings:
    functions = [github_sync, proof_profile_rebuild, resume_analyze]
    redis_settings = get_redis_settings()
    job_timeout = 60 * 30
