import logging
import time

import httpx

from app.core.config import settings
from app.core.errors import AppError
from app.schemas.user_job import JSearchJobResponse

logger = logging.getLogger(__name__)

API_BASE = "https://jsearch.p.rapidapi.com"
API_HOST = "jsearch.p.rapidapi.com"


def _headers() -> dict[str, str]:
    return {
        "X-RapidAPI-Key": settings.jsearch_api_key,
        "X-RapidAPI-Host": API_HOST,
        "Accept": "application/json",
    }


def search_jobs(
    query: str,
    *,
    cursor: str | None = None,
    num_pages: int = 1,
    country: str = "in",
    date_posted: str = "all",
) -> JSearchJobResponse:
    """GET /search-v2 — retry once on timeout/5xx; typed AppErrors on failure."""
    params: dict[str, str | int] = {
        "query": query,
        "num_pages": num_pages,
        "country": country,
        "date_posted": date_posted,
    }
    if cursor:
        params["cursor"] = cursor

    last_network_error: Exception | None = None

    for attempt in range(2):
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(
                    f"{API_BASE}/search-v2",
                    headers=_headers(),
                    params=params,
                )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_network_error = exc
            logger.warning(
                "jsearch_network attempt=%s error=%s",
                attempt + 1,
                type(exc).__name__,
            )
            if attempt == 0:
                time.sleep(0.5)
                continue
            raise AppError(
                "Job search provider timed out or is unreachable.",
                code="JOB_PROVIDER_UNAVAILABLE",
                status_code=502,
                retryable=True,
                details={"reason": type(exc).__name__},
            ) from exc

        if response.status_code == 429:
            raise AppError(
                "Job search quota exhausted. Try again later.",
                code="JOB_PROVIDER_QUOTA",
                status_code=429,
                retryable=True,
            )

        if response.status_code >= 500:
            logger.warning(
                "jsearch_5xx attempt=%s status=%s",
                attempt + 1,
                response.status_code,
            )
            if attempt == 0:
                time.sleep(0.5)
                continue
            raise AppError(
                "Job search provider is temporarily unavailable.",
                code="JOB_PROVIDER_UNAVAILABLE",
                status_code=502,
                retryable=True,
                details={"status_code": response.status_code},
            )

        if response.status_code >= 400:
            raise AppError(
                "Job search provider rejected the request.",
                code="JOB_PROVIDER_UNAVAILABLE",
                status_code=502,
                retryable=False,
                details={
                    "status_code": response.status_code,
                    "body": response.text[:500],
                },
            )

        return JSearchJobResponse.model_validate(response.json())

    raise AppError(
        "Job search provider timed out or is unreachable.",
        code="JOB_PROVIDER_UNAVAILABLE",
        status_code=502,
        retryable=True,
        details={
            "reason": type(last_network_error).__name__
            if last_network_error
            else "unknown"
        },
    )
