from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.job_match import evaluate_job_match
from app.helpers.jsearch_api import search_jobs
from app.models.career_memory import CareerMemory
from app.models.profile import Profile
from app.models.user_job import JobStatus, UserJob
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import (
    EvaluateJobRequest,
    JSearchJobResponse,
    UserJobRequest,
    UserJobResponse,
)


def _overlap_score(memory: CareerMemoryResponse, job) -> int:
    text = f"{job.job_title} {job.job_description or ''}".lower()
    skills = [s.lower() for s in (memory.skills or [])]
    return sum(1 for s in skills if s and s in text)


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


def list_user_jobs(user_id: int, db: Session) -> list[UserJobResponse]:
    jobs = db.scalars(
        select(UserJob)
        .where(UserJob.user_id == user_id)
        .order_by(UserJob.updated_at.desc())
    ).all()
    return [UserJobResponse.model_validate(job) for job in jobs]


def get_user_job(job_id: int, user_id: int, db: Session) -> UserJobResponse:
    job = db.scalar(
        select(UserJob).where(UserJob.id == job_id, UserJob.user_id == user_id)
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return UserJobResponse.model_validate(job)


def save_job(data: UserJobRequest, user_id: int, db: Session) -> UserJobResponse:
    job_exists = db.scalar(
        select(UserJob).where(
            UserJob.user_id == user_id, UserJob.external_job_id == data.external_job_id
        )
    )
    if job_exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already saved this job, please try updating status for same",
        )
    payload = data.model_dump(mode="json")

    job = UserJob(user_id=user_id, status=JobStatus.SAVED, **payload)
    db.add(job)
    db.commit()
    db.refresh(job)
    return UserJobResponse.model_validate(job)


def update_job_status(
    job_status: JobStatus, job_id: int, user_id: int, db: Session
) -> UserJobResponse:
    job_exists = db.scalar(
        select(UserJob).where(UserJob.user_id == user_id, UserJob.id == job_id)
    )
    if not job_exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job does not exist",
        )
    job_exists.status = job_status
    if job_status == JobStatus.APPLIED and job_exists.applied_at is None:
        job_exists.applied_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(job_exists)
    return UserJobResponse.model_validate(job_exists)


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
    print(query, "check")
    result = search_jobs(query=query, num_pages=2, country="in")

    jobs = result.data.jobs[:20]
    jobs.sort(key=lambda j: _overlap_score(memory, j), reverse=True)
    result.data.jobs = jobs
    return result


def evaluate_job(
    data: EvaluateJobRequest,
    user_id: int,
    db: Session,
    *,
    force: bool = False,
) -> UserJobResponse:
    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if not career_mem or not career_mem.memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Career memory not ready yet — build it first",
        )

    memory = CareerMemoryResponse.model_validate(career_mem.memory)
    job = db.scalar(
        select(UserJob).where(
            UserJob.user_id == user_id,
            UserJob.external_job_id == data.external_job_id,
        )
    )
    # Cache hit — already evaluated
    if job and job.evaluated_at is not None and not force:
        return UserJobResponse.model_validate(job)

    match = evaluate_job_match(
        memory,
        title=data.title,
        description=data.description or (job.description if job else None),
        employer_name=data.employer_name,
        location=data.location,
        user_id=user_id,
    )

    payload = data.model_dump(mode="json")

    if job is None:
        job = UserJob(user_id=user_id, status=JobStatus.SAVED, **payload)
        db.add(job)
    else:
        # refresh snapshot fields from request
        for key, value in payload.items():
            setattr(job, key, value)
    # storing evaluations by LLM
    job.match_score = match.match_score
    job.match_summary = match.match_summary
    job.missing_skills = match.missing_skills
    job.recommendations = match.recommendations
    job.evaluated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return UserJobResponse.model_validate(job)
