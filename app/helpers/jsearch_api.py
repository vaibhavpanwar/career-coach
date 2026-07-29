import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.user_job import JSearchJobResponse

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
    """GET /search-v2 — returns validated JSearchJobResponse."""
    params: dict[str, str | int] = {
        "query": query,
        "num_pages": num_pages,
        "country": country,
        "date_posted": date_posted,
    }
    if cursor:
        params["cursor"] = cursor

    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{API_BASE}/search-v2",
            headers=_headers(),
            params=params,
        )

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"JSearch search failed ({response.status_code}): {response.text[:500]}",
        )

    return JSearchJobResponse.model_validate(response.json())
