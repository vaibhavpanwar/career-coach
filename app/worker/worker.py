from sqlalchemy import select

from app.core.redis import get_redis_settings
from app.database.session import SessionLocal
from app.models import BackgroundJob
from app.services.background_job import (
    mark_failed,
    mark_running,
    mark_succeeded,
)
from app.services.github_repo import sync_repos


async def github_sync(ctx, job_id: int, user_id: int) -> str:
    db = SessionLocal()
    try:
        job = db.scalar(
            select(BackgroundJob).where(
                BackgroundJob.id == job_id,
                BackgroundJob.user_id == user_id,
            )
        )
        if job is None:
            return "missing"

        mark_running(db, job)

        try:
            # existing service — same logic, ab HTTP ke bahar
            result = sync_repos(user_id=user_id, db=db)
        except Exception as e:
            # can try re-fetch
            job = db.get(BackgroundJob, job_id)
            mark_failed(
                db,
                job,
                error={"code": "GITHUB_SYNC_FAILED", "message": str(e)},
            )
            raise  # ARQ ko pata chale fail hua (optional)

        job = db.get(BackgroundJob, job_id)
        mark_succeeded(db, job, result=result)
        return "ok"
    finally:
        db.close()


class WorkerSettings:
    functions = [github_sync]  # demo hata sakte ho
    redis_settings = get_redis_settings()
    job_timeout = 60 * 30
