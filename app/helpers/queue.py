import asyncio
from typing import Any

from arq import create_pool
from fastapi import status

from app.core.errors import AppError
from app.core.redis import get_redis_settings


async def _enqueue(func_name: str, *args: Any) -> None:
    redis = await create_pool(get_redis_settings())
    try:
        job = await redis.enqueue_job(func_name, *args)
        if job is None:
            raise AppError(
                "Could not enqueue job",
                code="QUEUE_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                retryable=True,
            )
    finally:
        await redis.aclose()


def enqueue_job(function_name: str, *args: Any) -> None:
    """Sync wrapper for FastAPI route handlers."""
    try:
        asyncio.run(_enqueue(function_name, *args))
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            "Job queue is unavailable",
            code="QUEUE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            retryable=True,
            details={"reason": str(exc)},
        ) from exc


def enqueue_github_sync(*, job_id: int, user_id: int) -> None:
    enqueue_job("github_sync", job_id, user_id)


def enqueue_proof_profile_rebuild(*, job_id: int, user_id: int) -> None:
    enqueue_job("proof_profile_rebuild", job_id, user_id)


def enqueue_resume_analyze(*, job_id: int, user_id: int, force: bool = False) -> None:
    enqueue_job("resume_analyze", job_id, user_id, force)
