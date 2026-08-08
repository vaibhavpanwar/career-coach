from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.models.user_job import JobStatus
from app.schemas.user_job import (
    GapPlanResponse,
    GapReportResponse,
    JobEvaluationResponse,
    JobSearchPreviewResponse,
    JobSearchRequest,
    RankedJobsResponse,
    ResumeBulletsResponse,
    UserJobResponse,
)
from app.services.gap_report import (
    evaluate_saved_job as evaluate_saved_job_service,
    generate_bullets_for_job,
    generate_gap_plan_for_job,
    get_gap_report,
)
from app.services.user_job import (
    fetch_user_jobs as fetch_user_jobs_service,
    get_user_job as get_user_job_service,
    list_user_jobs as list_user_jobs_service,
    preview_job_search as preview_job_search_service,
    run_job_search as run_job_search_service,
    update_job_status as update_job_service,
)

router = APIRouter(prefix="/user-jobs", tags=["user-jobs"])


@router.get("/search/preview", response_model=JobSearchPreviewResponse)
def preview_job_search(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobSearchPreviewResponse:
    """Autofill search draft. No JSearch call — user should edit then POST /search."""
    return preview_job_search_service(user_id=user.id, db=db)


@router.post("/search", response_model=RankedJobsResponse)
def run_job_search(
    body: JobSearchRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RankedJobsResponse:
    """Confirm prefs (saved by default), then hit JSearch + rank."""
    return run_job_search_service(user_id=user.id, db=db, body=body)


@router.get("/search", response_model=RankedJobsResponse)
def fetch_user_jobs(
    q: str | None = Query(
        None,
        description="One-off query override. Does not save prefs.",
        min_length=2,
        max_length=200,
    ),
    force: bool = Query(
        False,
        description="Skip short cache and hit JSearch again.",
    ),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RankedJobsResponse:
    """
    Legacy/convenience search.
    Without ?q=, requires confirmed job_search_prefs (409 otherwise).
    """
    return fetch_user_jobs_service(user_id=user.id, db=db, q=q, force=force)


@router.get("")
def list_user_jobs(
    status: JobStatus | None = Query(
        None,
        description=(
            "Filter by status. Default excludes recommended (pipeline only). "
            "Use status=recommended for search feed discoveries."
        ),
    ),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserJobResponse]:
    return list_user_jobs_service(user_id=user.id, db=db, status=status)


@router.post("/{job_id}/evaluate")
def evaluate_saved_job(
    job_id: int,
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> JobEvaluationResponse:
    return evaluate_saved_job_service(
        job_id=job_id, user_id=user.id, db=db, force=force
    )


@router.post("/{job_id}/bullets")
def generate_bullets(
    job_id: int,
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> ResumeBulletsResponse:
    return generate_bullets_for_job(job_id, user.id, db, force=force)


@router.post("/{job_id}/gap-plan")
def generate_gap_plan(
    job_id: int,
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> GapPlanResponse:
    return generate_gap_plan_for_job(job_id, user.id, db, force=force)


@router.post("/{job_id}/report")
def gap_report(
    job_id: int,
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> GapReportResponse:
    return get_gap_report(job_id, user.id, db, force=force)


@router.get("/{job_id}")
def get_user_job(
    job_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserJobResponse:
    return get_user_job_service(job_id=job_id, user_id=user.id, db=db)


@router.put("/{job_id}")
def update_job_status(
    job_id: int,
    status: JobStatus = Query(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserJobResponse:
    return update_job_service(job_status=status, user_id=user.id, job_id=job_id, db=db)
