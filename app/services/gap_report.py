from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.helpers.closest_work import find_closest_work
from app.helpers.job_artifacts import (
    artifact_fingerprint,
    assert_job_description_sufficient,
    assert_proof_profile_ready,
    get_owned_job,
)
from app.helpers.gap_plan import generate_gap_plan
from app.helpers.job_match import evaluate_job_match
from app.helpers.resume_bullets import (
    generate_resume_bullets,
    load_allowed_skill_slugs,
    validate_bullets,
)
from app.models.career_memory import CareerMemory
from app.models.job_artifacts import JobArtifact
from app.prompts.prompts import GAP_PLAN, JOB_MATCH, RESUME_BULLETS
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import (
    GapPlanResponse,
    GapPlanResult,
    GapReportResponse,
    JobEvaluationResponse,
    JobMatchResult,
    ResumeBulletsResponse,
    ResumeBulletsResult,
)

KIND_EVALUATION = "evaluation"
KIND_BULLETS = "resume_bullets"
KIND_GAP_PLAN = "gap_plan"


def _get_cached_artifact(
    user_job_id: int,
    kind: str,
    fingerprint: str,
    db: Session,
) -> JobArtifact | None:
    return db.scalar(
        select(JobArtifact).where(
            JobArtifact.user_job_id == user_job_id,
            JobArtifact.kind == kind,
            JobArtifact.input_fingerprint == fingerprint,
        )
    )


def evaluate_saved_job(
    job_id: int,
    user_id: int,
    db: Session,
    *,
    force: bool = False,
) -> JobEvaluationResponse:
    assert_proof_profile_ready(user_id, db)
    job = get_owned_job(job_id, user_id, db)
    assert_job_description_sufficient(job)

    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if not career_mem or not career_mem.memory:
        raise AppError(
            "Career memory not ready yet — build it first",
            code="CAREER_MEMORY_NOT_READY",
            status_code=404,
        )

    fingerprint = artifact_fingerprint(
        career_memory_updated_at=career_mem.updated_at,
        job_description=job.description,
        prompt_version=JOB_MATCH.version,
    )

    if not force:
        cached = _get_cached_artifact(job.id, KIND_EVALUATION, fingerprint, db)
        if cached is not None:
            content = JobMatchResult.model_validate(cached.content)
            closest = find_closest_work(user_id, content.missing_skills, db)

            return JobEvaluationResponse(
                user_job_id=job.id,
                match_score=content.match_score,
                match_summary=content.match_summary,
                missing_skills=content.missing_skills,
                recommendations=content.recommendations,
                cached=True,
                input_fingerprint=fingerprint,
                prompt_version=JOB_MATCH.version,
                closest_work=closest,
            )

    memory = CareerMemoryResponse.model_validate(career_mem.memory)
    match = evaluate_job_match(
        memory,
        user_id=user_id,
        title=job.title,
        description=job.description,
        employer_name=job.employer_name,
        location=job.location,
    )

    # mirror onto user_jobs for list/pipeline UI
    job.match_score = match.match_score
    job.match_summary = match.match_summary
    job.missing_skills = match.missing_skills
    job.recommendations = match.recommendations
    job.evaluated_at = datetime.now(timezone.utc)
    job.evaluation_model = settings.openai_model
    job.evaluation_prompt_version = JOB_MATCH.version

    db.add(
        JobArtifact(
            user_job_id=job.id,
            kind=KIND_EVALUATION,
            content=match.model_dump(mode="json"),
            model=settings.openai_model,
            prompt_version=JOB_MATCH.version,
            input_fingerprint=fingerprint,
        )
    )
    closest = find_closest_work(user_id, match.missing_skills, db)

    db.commit()

    return JobEvaluationResponse(
        user_job_id=job.id,
        match_score=match.match_score,
        match_summary=match.match_summary,
        missing_skills=match.missing_skills,
        recommendations=match.recommendations,
        cached=False,
        input_fingerprint=fingerprint,
        prompt_version=JOB_MATCH.version,
        closest_work=closest,
    )


def generate_bullets_for_job(
    job_id: int, user_id: int, db: Session, *, force: bool = False
) -> ResumeBulletsResponse:
    assert_proof_profile_ready(user_id, db)
    job = get_owned_job(job_id, user_id, db)
    assert_job_description_sufficient(job)
    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))

    if not career_mem or not career_mem.memory:
        raise AppError(
            "Career memory not ready", code="CAREER_MEMORY_NOT_READY", status_code=404
        )

    fingerprint = artifact_fingerprint(
        career_memory_updated_at=career_mem.updated_at,
        job_description=job.description,
        prompt_version=RESUME_BULLETS.version,
    )
    if not force:
        cached = _get_cached_artifact(job.id, KIND_BULLETS, fingerprint, db)
        if cached:
            result = ResumeBulletsResult.model_validate(cached.content)
            return ResumeBulletsResponse(
                user_job_id=job.id,
                bullets=result.bullets,
                cached=True,
                input_fingerprint=fingerprint,
                prompt_version=RESUME_BULLETS.version,
            )

    allowed = load_allowed_skill_slugs(user_id, db)
    if not allowed:
        raise AppError(
            "No provable skills yet — rebuild Proof Profile / add GitHub evidence.",
            code="PROFILE_NOT_READY",
            status_code=409,
        )
    memory = CareerMemoryResponse.model_validate(career_mem.memory)

    raw = generate_resume_bullets(
        memory=memory,
        user_id=user_id,
        title=job.title,
        description=job.description,
        employer_name=job.employer_name,
        location=job.location,
        allowed_skills=sorted(allowed),
    )
    bullets, stripped = validate_bullets(raw.bullets, allowed)
    content = ResumeBulletsResult(bullets=bullets)

    db.add(
        JobArtifact(
            user_job_id=job.id,
            kind=KIND_BULLETS,
            content=content.model_dump(mode="json"),
            model=settings.openai_model,
            prompt_version=RESUME_BULLETS.version,
            input_fingerprint=fingerprint,
        )
    )
    db.commit()
    return ResumeBulletsResponse(
        user_job_id=job.id,
        bullets=bullets,
        cached=False,
        input_fingerprint=fingerprint,
        prompt_version=RESUME_BULLETS.version,
        stripped_unproven_tags=stripped,
    )


def generate_gap_plan_for_job(
    job_id: int, user_id: int, db: Session, *, force: bool = False
) -> GapPlanResponse:
    assert_proof_profile_ready(user_id, db)
    job = get_owned_job(job_id, user_id, db)
    assert_job_description_sufficient(job)

    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if not career_mem or not career_mem.memory:
        raise AppError(
            "Career memory not ready",
            code="CAREER_MEMORY_NOT_READY",
            status_code=404,
        )

    missing = list(job.missing_skills or [])
    if not missing:
        raise AppError(
            "Evaluate this job first so missing skills are known.",
            code="EVALUATION_REQUIRED",
            status_code=409,
            details={"hint": f"POST /user-jobs/{job_id}/evaluate"},
        )

    fingerprint = artifact_fingerprint(
        career_memory_updated_at=career_mem.updated_at,
        job_description=job.description,
        prompt_version=GAP_PLAN.version,
    )

    closest = find_closest_work(user_id, missing, db)

    if not force:
        cached = _get_cached_artifact(job.id, KIND_GAP_PLAN, fingerprint, db)
        if cached is not None:
            result = GapPlanResult.model_validate(cached.content)
            return GapPlanResponse(
                user_job_id=job.id,
                summary=result.summary,
                steps=result.steps,
                closest_work=closest,
                cached=True,
                input_fingerprint=fingerprint,
                prompt_version=GAP_PLAN.version,
            )

    memory = CareerMemoryResponse.model_validate(career_mem.memory)
    result = generate_gap_plan(
        memory=memory,
        user_id=user_id,
        title=job.title,
        description=job.description,
        employer_name=job.employer_name,
        location=job.location,
        missing_skills=missing,
        closest_work=closest,
    )

    db.add(
        JobArtifact(
            user_job_id=job.id,
            kind=KIND_GAP_PLAN,
            content=result.model_dump(mode="json"),
            model=settings.openai_model,
            prompt_version=GAP_PLAN.version,
            input_fingerprint=fingerprint,
        )
    )
    db.commit()

    return GapPlanResponse(
        user_job_id=job.id,
        summary=result.summary,
        steps=result.steps,
        closest_work=closest,
        cached=False,
        input_fingerprint=fingerprint,
        prompt_version=GAP_PLAN.version,
    )


def get_gap_report(
    job_id: int, user_id: int, db: Session, *, force: bool = False
) -> GapReportResponse:
    """Assemble evaluate + bullets + gap-plan. Second open is mostly cache hits."""
    evaluation = evaluate_saved_job(job_id, user_id, db, force=force)
    bullets = generate_bullets_for_job(job_id, user_id, db, force=force)
    gap_plan = generate_gap_plan_for_job(job_id, user_id, db, force=force)

    return GapReportResponse(
        user_job_id=job_id,
        evaluation=evaluation,
        bullets=bullets,
        gap_plan=gap_plan,
        cached=evaluation.cached and bullets.cached and gap_plan.cached,
    )
