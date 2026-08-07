from fastapi import APIRouter, Depends, File, UploadFile, Query
from sqlalchemy.orm import Session

from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.resume import ResumeResponse, ResumeUpdateRequest
from app.schemas.resume_ai import ResumeIntelligence
from app.services.resume import (
    create_resume as create_resume_service,
    update_resume as update_resume_service,
    get_resume as get_resume_service,
    analyze_resume as analyze_resume_service,
)

router = APIRouter(prefix="/resume", tags=["resume"])


@router.get("")
def get_resume(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ResumeResponse:
    return get_resume_service(user_id=user.id, db=db)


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


@router.post("/analyze")
def analyze_resume(
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> ResumeIntelligence:
    return analyze_resume_service(force=force, user_id=user.id, db=db)
