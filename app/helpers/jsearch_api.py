import logging
import time
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import AppError
from app.schemas.user_job import JSearchJobResponse

logger = logging.getLogger(__name__)

API_BASE = "https://jsearch.p.rapidapi.com"
API_HOST = "jsearch.p.rapidapi.com"

DATE_POSTED_VALUES = frozenset({"all", "today", "3days", "week", "month"})
EMPLOYMENT_TYPES = frozenset({"FULLTIME", "CONTRACTOR", "PARTTIME", "INTERN"})
JOB_REQUIREMENTS = frozenset(
    {
        "under_3_years_experience",
        "more_than_3_years_experience",
        "no_experience",
        "no_degree",
    }
)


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
    page: int = 1,
    country: str = "in",
    language: str | None = None,
    date_posted: str = "week",
    work_from_home: bool | None = None,
    employment_types: list[str] | None = None,
    job_requirements: list[str] | None = None,
    radius_km: int | None = None,
) -> JSearchJobResponse:
    """
    GET /search-v2 with the filters JSearch documents.

    Useful knobs for the product:
      - date_posted: freshness (default week — not stale "all")
      - work_from_home: remote-only
      - employment_types: FULLTIME, CONTRACTOR, PARTTIME, INTERN
      - job_requirements: experience / degree bands Google for Jobs exposes
      - country / language / radius_km
    """
    if date_posted not in DATE_POSTED_VALUES:
        date_posted = "week"

    params: dict[str, Any] = {
        "query": query,
        "num_pages": max(1, min(num_pages, 10)),
        "page": max(1, min(page, 50)),
        "country": country.lower(),
        "date_posted": date_posted,
    }
    if cursor:
        params["cursor"] = cursor
    if language:
        params["language"] = language
    if work_from_home is True:
        params["work_from_home"] = "true"
    if employment_types:
        cleaned = [t.upper() for t in employment_types if t.upper() in EMPLOYMENT_TYPES]
        if cleaned:
            params["employment_types"] = ",".join(cleaned)
    if job_requirements:
        cleaned_req = [r for r in job_requirements if r in JOB_REQUIREMENTS]
        if cleaned_req:
            params["job_requirements"] = ",".join(cleaned_req)
    if radius_km is not None and radius_km > 0:
        params["radius"] = str(radius_km)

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
