import time
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.job_match import evaluate_job_match
from app.helpers.job_rank import rank_jobs
from app.helpers.jsearch_api import search_jobs
from app.models import JobSearch
from app.models.career_memory import CareerMemory
from app.models.profile import Profile
from app.models.user_job import JobStatus, UserJob
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import (
    EvaluateJobRequest,
    JSearchJob,
    RankedJobItem,
    RankedJobsResponse,
    UserJobRequest,
    UserJobResponse,
)


def _build_search_query(
    memory: CareerMemoryResponse | None,
    profile: Profile | None,
    *,
    user_query: str | None = None,
) -> tuple[str, str]:
    """
    Returns (query, role_source).

    Priority when user_query is empty:
      target_role → preferred_roles → recommended_role → current_role → skills_fallback
    """
    if user_query and user_query.strip():
        return user_query.strip(), "user"

    role: str | None = None
    role_source = "target_role"

    if profile and profile.target_role:
        role = profile.target_role
        role_source = "target_role"
    elif profile and profile.preferred_roles:
        role = profile.preferred_roles[0]
        role_source = "preferred_role"
    elif memory and memory.recommended_roles:
        role = memory.recommended_roles[0]
        role_source = "recommended_role"
    elif profile and profile.current_role:
        role = profile.current_role
        role_source = "current_role"
    elif memory and memory.skills:
        role = " ".join(memory.skills[:3]) + " developer"
        role_source = "skills_fallback"

    if not role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Set target_role or preferred_roles on your profile "
                "(or pass ?q=...), or build career memory first"
            ),
        )

    parts = [role]
    if profile and profile.preferred_locations:
        parts.append(f"in {profile.preferred_locations[0]}")
    if profile and profile.experience_years is not None:
        years = profile.experience_years
        parts.append(f"{max(0, years - 2)}-{years + 2} years of experience")
    return " ".join(parts), role_source


def _parse_posted_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _location_from_job(job: JSearchJob) -> str | None:
    if job.job_location:
        return job.job_location
    parts = [p for p in (job.job_city, job.job_state, job.job_country) if p]
    return ", ".join(parts) if parts else None


def _upsert_jsearch_job(
    user_id: int,
    job: JSearchJob,
    db: Session,
    *,
    overlap_score: Decimal | None = None,
    required_skill_ids: list[int] | None = None,
) -> UserJob:
    """Insert or refresh snapshot fields. Never overwrite status / LLM eval."""
    existing = db.scalar(
        select(UserJob).where(
            UserJob.user_id == user_id,
            UserJob.external_job_id == job.job_id,
        )
    )

    location = _location_from_job(job)
    posted_at = _parse_posted_at(job.job_posted_at_datetime_utc)
    raw = job.model_dump(mode="json")

    salary_min = int(job.job_min_salary) if job.job_min_salary is not None else None
    salary_max = int(job.job_max_salary) if job.job_max_salary is not None else None

    if existing is None:
        row = UserJob(
            user_id=user_id,
            external_job_id=job.job_id,
            title=job.job_title,
            employer_name=job.employer_name,
            employer_logo=job.employer_logo,
            location=location,
            description=job.job_description,
            apply_link=job.job_apply_link,
            employment_type=job.job_employment_type,
            is_remote=job.job_is_remote,
            status=JobStatus.SAVED,
            source="jsearch",
            job_posted_at=posted_at,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_period=job.job_salary_period,
            overlap_score=overlap_score,
            required_skill_ids=required_skill_ids,
            raw_payload=raw,
        )
        db.add(row)
        return row

    # refresh listing snapshot only
    existing.title = job.job_title
    existing.employer_name = job.employer_name
    existing.employer_logo = job.employer_logo
    existing.location = location
    existing.description = job.job_description
    existing.apply_link = job.job_apply_link
    existing.employment_type = job.job_employment_type
    existing.is_remote = job.job_is_remote
    existing.job_posted_at = posted_at
    existing.salary_min = salary_min
    existing.salary_max = salary_max
    existing.salary_period = job.job_salary_period
    existing.overlap_score = overlap_score
    existing.required_skill_ids = required_skill_ids
    existing.raw_payload = raw
    existing.source = "jsearch"
    return existing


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


def fetch_user_jobs(
    user_id: int,
    db: Session,
    *,
    q: str | None = None,
) -> RankedJobsResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))

    memory: CareerMemoryResponse | None = None
    if career_mem and career_mem.memory:
        memory = CareerMemoryResponse.model_validate(career_mem.memory)

    has_profile_role = bool(
        profile
        and (
            profile.target_role
            or profile.preferred_roles
            or profile.current_role
        )
    )
    if not q and memory is None and not has_profile_role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Set target_role / preferred_roles, pass ?q=..., or build career memory first",
        )

    query, role_source = _build_search_query(memory, profile, user_query=q)
    country = (profile.country if profile and profile.country else "in").lower()
    params = {"num_pages": 2, "date_posted": "all"}

    t0 = time.perf_counter()
    result = search_jobs(
        query=query,
        num_pages=params["num_pages"],
        country=country,
        date_posted=params["date_posted"],
    )
    provider_ms = int((time.perf_counter() - t0) * 1000)

    ranked = rank_jobs(result.data.jobs, user_id, db)

    for r in ranked:
        _upsert_jsearch_job(
            user_id,
            r.job,
            db,
            overlap_score=r.overlap_score,
            required_skill_ids=r.matched_skill_ids,
        )

    db.add(
        JobSearch(
            user_id=user_id,
            query=query,
            country=country,
            params={**params, "role_source": role_source},
            result_count=len(ranked),
            provider_ms=provider_ms,
        )
    )
    db.commit()

    return RankedJobsResponse(
        query=query,
        country=country,
        role_source=role_source,
        result_count=len(ranked),
        provider_ms=provider_ms,
        jobs=[
            RankedJobItem(
                job=r.job,
                overlap_score=r.overlap_score,
                strong_skills=r.strong_skills,
                missing_skills=r.missing_skills,
                insufficient_description=r.insufficient_description,
            )
            for r in ranked
        ],
    )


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
