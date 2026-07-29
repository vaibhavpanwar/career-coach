from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.jsearch_api import search_jobs
from app.models.career_memory import CareerMemory
from app.models.profile import Profile
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import JSearchJobResponse


def _build_search_query(memory: CareerMemoryResponse, profile: Profile | None) -> str:
    """Rule-based query from career memory"""
    role = None
    if memory.recommended_roles:
        role = memory.recommended_roles[0]
    elif profile and profile.current_role:
        role = profile.current_role
    elif memory.skills:
        role = " ".join(memory.skills[:3]) + " developer"

    if not role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough career memory to build a job search query",
        )

    parts = [role]

    if profile and profile.preferred_locations:
        parts.append(f"in {profile.preferred_locations[0]}")

    if profile and profile.experience_years is not None:
        years = profile.experience_years
        low = max(0, years - 2)
        high = years + 2
        parts.append(f"{low}-{high} years of experience")

    return " ".join(parts)


def fetch_user_jobs(user_id: int, db: Session) -> JSearchJobResponse:
    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if not career_mem or not career_mem.memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Career memory not ready yet — build it first",
        )

    memory = CareerMemoryResponse.model_validate(career_mem.memory)
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))

    query = _build_search_query(memory, profile)

    result = search_jobs(query=query, num_pages=2, country="in")

    result.data.jobs = result.data.jobs[:20]
    return result
