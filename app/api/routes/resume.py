from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session
from starlette.status import HTTP_202_ACCEPTED

from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.core.errors import AppError
from app.database.session import get_db
from app.helpers.queue import enqueue_resume_analyze
from app.schemas.background_job import BackgroundJobResponse
from app.schemas.resume import ResumeResponse, ResumeUpdateRequest
from app.schemas.resume_ai import ResumeIntelligence
from app.services.background_job import KIND_RESUME_ANALYZE, start_job
from app.services.resume import (
    create_resume as create_resume_service,
    get_cached_intelligence,
    get_resume as get_resume_service,
    get_resume_file as get_resume_file_service,
    get_resume_file_headers,
    require_resume_for_analyze,
    update_resume as update_resume_service,
)

router = APIRouter(prefix="/resume", tags=["resume"])


@router.get("")
def get_resume(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ResumeResponse:
    return get_resume_service(user_id=user.id, db=db)


@router.get("/file")
def get_resume_file(user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Stream the uploaded resume PDF for inline browser preview (iframe)."""
    resume, data = get_resume_file_service(user_id=user.id, db=db)
    return Response(content=data, headers=get_resume_file_headers(resume))


@router.post("")
def create_resume(
    file: UploadFile = File(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeResponse:
    return create_resume_service(user_id=user.id, file=file, db=db)


@router.put("")
def update_resume(
    data: ResumeUpdateRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeResponse:
    return update_resume_service(user_id=user.id, data=data, db=db)


@router.get("/intelligence", response_model=ResumeIntelligence)
def get_resume_intelligence(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeIntelligence:
    """Read cached analyze result after the background job succeeds."""
    cached = get_cached_intelligence(user.id, db)
    if cached is None:
        raise AppError(
            "Resume intelligence not ready yet. Run analyze and poll the job.",
            code="RESUME_INTELLIGENCE_NOT_READY",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return cached


@router.post("/analyze")
def analyze_resume(
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
):
    """
    Cache hit (force=false) → 200 intelligence.
    Otherwise → 202 background job; poll GET /jobs/{id}, then GET /resume/intelligence.
    """
    require_resume_for_analyze(user.id, db)

    if not force:
        cached = get_cached_intelligence(user.id, db)
        if cached is not None:
            return cached

    def _enqueue(*, job_id: int, user_id: int) -> None:
        enqueue_resume_analyze(job_id=job_id, user_id=user_id, force=force)

    job = start_job(
        db,
        user_id=user.id,
        kind=KIND_RESUME_ANALYZE,
        enqueue=_enqueue,
    )
    return JSONResponse(
        status_code=HTTP_202_ACCEPTED,
        content=jsonable_encoder(BackgroundJobResponse.model_validate(job)),
    )
