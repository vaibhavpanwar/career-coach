import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.helpers.job_rank import RankedJob, rank_jobs
from app.helpers.jsearch_api import search_jobs
from app.models import JobSearch
from app.models.career_memory import CareerMemory
from app.models.profile import Profile
from app.models.skill import Skill
from app.models.user_job import JobStatus, UserJob
from app.models.user_skill import UserSkill
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import (
    JobSearchPrefs,
    JobSearchPreviewResponse,
    JobSearchRequest,
    JSearchJob,
    RankedJobItem,
    RankedJobsResponse,
    UserJobResponse,
)

SEARCH_CACHE_TTL = timedelta(minutes=10)
PROVIDER_ERROR_CODES = frozenset({"JOB_PROVIDER_QUOTA", "JOB_PROVIDER_UNAVAILABLE"})

# Resume / LLM guesses — never treat as confirmed search intent.
_INFERRED_TITLE_SOURCES = frozenset(
    {"current_role", "recommended_role", "skills_fallback", "none"}
)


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


def _ranked_items(ranked: list[RankedJob]) -> list[RankedJobItem]:
    return [
        RankedJobItem(
            job=r.job,
            overlap_score=r.overlap_score,
            strong_skills=r.strong_skills,
            missing_skills=r.missing_skills,
            insufficient_description=r.insufficient_description,
        )
        for r in ranked
    ]


def _items_payload(items: list[RankedJobItem]) -> list[dict[str, Any]]:
    return [item.model_dump(mode="json") for item in items]


def _suggested_skills(user_id: int, db: Session, *, limit: int = 5) -> list[str]:
    """Proven / hidden first — evidence-backed stack for query enrichment."""
    rows = db.execute(
        select(UserSkill, Skill)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .where(UserSkill.user_id == user_id)
    ).all()
    order = {"proven": 0, "hidden": 1, "attested": 2}
    ranked = sorted(
        rows,
        key=lambda pair: (order.get(pair[0].verdict, 9), -(pair[0].confidence or 0)),
    )
    out: list[str] = []
    for us, skill in ranked:
        if us.verdict not in ("proven", "hidden", "attested"):
            continue
        name = skill.canonical_name or skill.slug
        if name and name not in out:
            out.append(name)
        if len(out) >= limit:
            break
    return out


def _title_from_profile(
    profile: Profile | None,
    memory: CareerMemoryResponse | None,
) -> tuple[str | None, str]:
    """
    Priority for *suggestion* only:
      target_role → preferred_roles → recommended_role → current_role → skills
    User must confirm before we treat inferred titles as search intent.
    """
    if profile and profile.target_role and profile.target_role.strip():
        return profile.target_role.strip(), "target_role"
    if profile and profile.preferred_roles:
        role = (profile.preferred_roles[0] or "").strip()
        if role:
            return role, "preferred_role"
    if memory and memory.recommended_roles:
        role = (memory.recommended_roles[0] or "").strip()
        if role:
            return role, "recommended_role"
    if profile and profile.current_role and profile.current_role.strip():
        return profile.current_role.strip(), "current_role"
    if memory and memory.skills:
        return (" ".join(memory.skills[:3]) + " developer").strip(), "skills_fallback"
    return None, "none"


def build_query_from_prefs(prefs: JobSearchPrefs) -> str:
    parts = [prefs.title.strip()]
    if prefs.include_skills_in_query and prefs.skills:
        parts.extend(prefs.skills[:5])
    if prefs.location and prefs.location.strip():
        parts.append(f"in {prefs.location.strip()}")
    if prefs.include_experience_in_query and prefs.experience_years is not None:
        y = prefs.experience_years
        parts.append(f"{max(0, y - 2)}-{y + 2} years")
    return " ".join(parts)


def provider_params_from_prefs(prefs: JobSearchPrefs) -> dict[str, Any]:
    params: dict[str, Any] = {
        "country": prefs.country,
        "date_posted": prefs.date_posted,
        "num_pages": prefs.num_pages,
        "work_from_home": prefs.work_from_home,
    }
    if prefs.employment_types:
        params["employment_types"] = list(prefs.employment_types)
    if prefs.job_requirements:
        params["job_requirements"] = list(prefs.job_requirements)
    if prefs.radius_km:
        params["radius_km"] = prefs.radius_km
    if prefs.language:
        params["language"] = prefs.language
    return params


def _prefs_from_stored(raw: dict[str, Any] | None) -> JobSearchPrefs | None:
    if not raw:
        return None
    try:
        return JobSearchPrefs.model_validate(raw)
    except Exception:
        return None


def _build_initial_prefs(
    profile: Profile | None,
    memory: CareerMemoryResponse | None,
    *,
    suggested_skills: list[str],
) -> tuple[JobSearchPrefs, str, bool, str | None]:
    stored = _prefs_from_stored(profile.job_search_prefs if profile else None)
    if stored is not None and (profile.job_search_prefs or {}).get("confirmed"):
        return stored, "saved_prefs", False, None

    title, title_source = _title_from_profile(profile, memory)
    if not title:
        raise AppError(
            "Set a target role on your profile, or enter a job title to search.",
            code="SEARCH_TITLE_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    needs = title_source in _INFERRED_TITLE_SOURCES
    warning = None
    if needs:
        warning = (
            "This title was inferred from your resume / current role — not a goal "
            "you confirmed. Change it if you are targeting a different track "
            "(e.g. Frontend while your resume says .NET)."
        )

    location = None
    if profile and profile.preferred_locations:
        location = profile.preferred_locations[0]
    country = (profile.country if profile and profile.country else "in").lower()

    draft = {
        "title": title,
        "location": location,
        "country": country,
        "experience_years": profile.experience_years if profile else None,
        "skills": suggested_skills,
        "include_skills_in_query": True,
        "include_experience_in_query": False,
        "date_posted": "week",
        "work_from_home": False,
        "employment_types": [],
        "job_requirements": [],
        "num_pages": 2,
    }
    if stored is not None:
        draft.update(
            {
                k: v
                for k, v in stored.model_dump(mode="json").items()
                if v is not None and v != [] and v != ""
            }
        )
        # Keep inferred warning until user confirms once.
        needs = True
        warning = warning or (
            "Confirm these search preferences so we stop guessing from your resume."
        )

    prefs = JobSearchPrefs.model_validate(draft)
    source = title_source if stored is None else "draft_prefs"
    return prefs, source, needs, warning


def save_job_search_prefs(
    db: Session,
    profile: Profile,
    prefs: JobSearchPrefs,
) -> None:
    """Persist confirmed prefs + mirror title/location onto profile fields."""
    payload = prefs.model_dump(mode="json")
    payload["confirmed"] = True
    profile.job_search_prefs = payload
    profile.target_role = prefs.title
    if prefs.location:
        locs = list(profile.preferred_locations or [])
        if not locs:
            profile.preferred_locations = [prefs.location]
        elif locs[0] != prefs.location:
            profile.preferred_locations = [prefs.location, *[x for x in locs if x != prefs.location]]
    profile.country = prefs.country.lower()
    if prefs.experience_years is not None:
        profile.experience_years = prefs.experience_years
    db.add(profile)
    db.commit()
    db.refresh(profile)


def preview_job_search(user_id: int, db: Session) -> JobSearchPreviewResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    memory = (
        CareerMemoryResponse.model_validate(career_mem.memory)
        if career_mem and career_mem.memory
        else None
    )
    suggested = _suggested_skills(user_id, db)
    prefs, title_source, needs, warning = _build_initial_prefs(
        profile, memory, suggested_skills=suggested
    )
    confirmed = bool(profile and (profile.job_search_prefs or {}).get("confirmed"))
    query = build_query_from_prefs(prefs)
    return JobSearchPreviewResponse(
        prefs=prefs,
        query=query,
        provider_params=provider_params_from_prefs(prefs),
        title_source=title_source,
        needs_confirmation=needs and not confirmed,
        warning=warning if not confirmed else None,
        suggested_skills=suggested,
        confirmed=confirmed,
    )


def _response_from_search_row(
    row: JobSearch,
    *,
    is_stale: bool,
    prefs: JobSearchPrefs | None = None,
) -> RankedJobsResponse | None:
    if row.results is None:
        return None
    try:
        jobs = [RankedJobItem.model_validate(item) for item in row.results]
    except Exception:
        return None
    params = row.params or {}
    return RankedJobsResponse(
        query=row.query,
        country=row.country,
        role_source=str(params.get("role_source") or "cache"),
        result_count=row.result_count,
        provider_ms=row.provider_ms,
        is_stale=is_stale,
        prefs=prefs,
        provider_params={
            k: v
            for k, v in params.items()
            if k
            in {
                "date_posted",
                "work_from_home",
                "employment_types",
                "job_requirements",
                "num_pages",
                "radius_km",
                "language",
                "country",
            }
        },
        jobs=jobs,
    )


def _find_cached_search(
    user_id: int,
    query: str,
    country: str,
    db: Session,
    *,
    prefs: JobSearchPrefs,
    max_age: timedelta | None,
) -> JobSearch | None:
    stmt = (
        select(JobSearch)
        .where(
            JobSearch.user_id == user_id,
            JobSearch.query == query,
            JobSearch.country == country,
            JobSearch.results.is_not(None),
        )
        .order_by(JobSearch.created_at.desc())
    )
    if max_age is not None:
        cutoff = datetime.now(timezone.utc) - max_age
        stmt = stmt.where(JobSearch.created_at >= cutoff)

    rows = db.scalars(stmt).all()
    want = provider_params_from_prefs(prefs)
    for row in rows:
        params = row.params or {}
        if (
            params.get("date_posted") == want.get("date_posted")
            and bool(params.get("work_from_home")) == bool(want.get("work_from_home"))
            and params.get("employment_types") == want.get("employment_types")
            and params.get("job_requirements") == want.get("job_requirements")
        ):
            return row
    return None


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
    expires_at = _parse_posted_at(job.job_offer_expiration_datetime_utc)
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
            job_expires_at=expires_at,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=job.job_salary_currency,
            salary_period=job.job_salary_period,
            overlap_score=overlap_score,
            required_skill_ids=required_skill_ids,
            raw_payload=raw,
        )
        db.add(row)
        return row

    existing.title = job.job_title
    existing.employer_name = job.employer_name
    existing.employer_logo = job.employer_logo
    existing.location = location
    existing.description = job.job_description
    existing.apply_link = job.job_apply_link
    existing.employment_type = job.job_employment_type
    existing.is_remote = job.job_is_remote
    existing.job_posted_at = posted_at
    existing.job_expires_at = expires_at
    existing.salary_min = salary_min
    existing.salary_max = salary_max
    existing.salary_currency = job.job_salary_currency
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
        raise AppError(
            "Job not found",
            code="JOB_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return UserJobResponse.model_validate(job)


def update_job_status(
    job_status: JobStatus, job_id: int, user_id: int, db: Session
) -> UserJobResponse:
    job_exists = db.scalar(
        select(UserJob).where(UserJob.user_id == user_id, UserJob.id == job_id)
    )
    if not job_exists:
        raise AppError(
            "Job does not exist",
            code="JOB_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    job_exists.status = job_status
    if job_status == JobStatus.APPLIED and job_exists.applied_at is None:
        job_exists.applied_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(job_exists)
    return UserJobResponse.model_validate(job_exists)


def _run_provider_search(
    user_id: int,
    db: Session,
    *,
    prefs: JobSearchPrefs,
    role_source: str,
    force: bool,
) -> RankedJobsResponse:
    query = build_query_from_prefs(prefs)
    country = prefs.country.lower()
    provider_params = provider_params_from_prefs(prefs)
    params = {
        **provider_params,
        "role_source": role_source,
        "include_skills_in_query": prefs.include_skills_in_query,
        "include_experience_in_query": prefs.include_experience_in_query,
        "skills": prefs.skills,
        "title": prefs.title,
        "location": prefs.location,
    }

    if not force:
        cached = _find_cached_search(
            user_id, query, country, db, prefs=prefs, max_age=SEARCH_CACHE_TTL
        )
        cached_response = (
            _response_from_search_row(cached, is_stale=False, prefs=prefs)
            if cached
            else None
        )
        if cached_response is not None:
            return cached_response

    try:
        t0 = time.perf_counter()
        result = search_jobs(
            query=query,
            num_pages=prefs.num_pages,
            country=country,
            language=prefs.language,
            date_posted=prefs.date_posted,
            work_from_home=True if prefs.work_from_home else None,
            employment_types=list(prefs.employment_types) or None,
            job_requirements=list(prefs.job_requirements) or None,
            radius_km=prefs.radius_km,
        )
        provider_ms = int((time.perf_counter() - t0) * 1000)
    except AppError as exc:
        if exc.code in PROVIDER_ERROR_CODES:
            stale_row = _find_cached_search(
                user_id, query, country, db, prefs=prefs, max_age=None
            )
            stale = (
                _response_from_search_row(stale_row, is_stale=True, prefs=prefs)
                if stale_row
                else None
            )
            if stale is not None:
                return stale
        raise

    ranked = rank_jobs(result.data.jobs, user_id, db)
    items = _ranked_items(ranked)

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
            params=params,
            result_count=len(items),
            provider_ms=provider_ms,
            results=_items_payload(items),
        )
    )
    db.commit()

    return RankedJobsResponse(
        query=query,
        country=country,
        role_source=role_source,
        result_count=len(items),
        provider_ms=provider_ms,
        is_stale=False,
        prefs=prefs,
        provider_params=provider_params,
        jobs=items,
    )


def run_job_search(
    user_id: int, db: Session, body: JobSearchRequest
) -> RankedJobsResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile is None:
        raise AppError(
            "Create a profile before searching for jobs.",
            code="PROFILE_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    prefs = body.prefs
    if body.save_preferences:
        save_job_search_prefs(db, profile, prefs)
        role_source = "user_confirmed"
    else:
        role_source = "request_ephemeral"

    return _run_provider_search(
        user_id,
        db,
        prefs=prefs,
        role_source=role_source,
        force=body.force,
    )


def fetch_user_jobs(
    user_id: int,
    db: Session,
    *,
    q: str | None = None,
    force: bool = False,
) -> RankedJobsResponse:
    """
    Legacy GET /search.
    - If ?q= is set: one-off query (does not overwrite confirmed prefs).
    - Else: only runs when the user has confirmed job_search_prefs.
    """
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))

    if q and q.strip():
        preview = preview_job_search(user_id, db)
        prefs = preview.prefs.model_copy(update={"title": q.strip(), "skills": []})
        prefs = JobSearchPrefs.model_validate(
            {
                **prefs.model_dump(),
                "title": q.strip(),
                "include_skills_in_query": False,
            }
        )
        return _run_provider_search(
            user_id,
            db,
            prefs=prefs,
            role_source="user",
            force=force,
        )

    if not profile or not (profile.job_search_prefs or {}).get("confirmed"):
        raise AppError(
            "Confirm your job search preferences before running a search. "
            "Resume-inferred titles (e.g. .NET) must not silently drive recommendations.",
            code="SEARCH_CONFIRM_REQUIRED",
            status_code=status.HTTP_409_CONFLICT,
            details={"hint": "GET /user-jobs/search/preview then POST /user-jobs/search"},
            retryable=False,
        )

    prefs = _prefs_from_stored(profile.job_search_prefs)
    if prefs is None:
        raise AppError(
            "Saved search preferences are invalid. Open the search preview and save again.",
            code="SEARCH_PREFS_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    return _run_provider_search(
        user_id,
        db,
        prefs=prefs,
        role_source="saved_prefs",
        force=force,
    )
