from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.models.user_job import JobStatus
from app.schemas.user_job import (
    EvaluateJobRequest,
    RankedJobsResponse,
    UserJobRequest,
    UserJobResponse,
)
from app.services.user_job import (
    fetch_user_jobs as fetch_user_jobs_service,
    save_job as save_job_service,
    list_user_jobs as list_user_jobs_service,
    get_user_job as get_user_job_service,
    update_job_status as update_job_service,
    evaluate_job as evaluate_job_service,
)

router = APIRouter(prefix="/user-jobs", tags=["user-jobs"])


@router.get("/search")
def fetch_user_jobs(
    q: str | None = Query(
        None,
        description="Optional full search query override. If omitted, built from profile.",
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
    return fetch_user_jobs_service(user_id=user.id, db=db, q=q, force=force)


@router.get("")
def list_user_jobs(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> list[UserJobResponse]:
    return list_user_jobs_service(user_id=user.id, db=db)


@router.post("/evaluate")
def evaluate_job(
    data: EvaluateJobRequest,
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> UserJobResponse:
    return evaluate_job_service(data=data, user_id=user.id, db=db, force=force)


@router.get("/{job_id}")
def get_user_job(
    job_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserJobResponse:
    return get_user_job_service(job_id=job_id, user_id=user.id, db=db)


@router.post("")
def save_job(
    data: UserJobRequest, user=Depends(get_current_user), db: Session = Depends(get_db)
) -> UserJobResponse:
    return save_job_service(data=data, user_id=user.id, db=db)


@router.put("/{job_id}")
def update_job_status(
    job_id: int,
    status: JobStatus = Query(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserJobResponse:
    return update_job_service(job_status=status, user_id=user.id, job_id=job_id, db=db)
