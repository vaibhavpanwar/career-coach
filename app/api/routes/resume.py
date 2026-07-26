from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.resume import ResumeRequest, ResumeResponse, ResumeUpdateRequest
from app.services.resume import (
    create_resume as create_resume_service,
    update_resume as update_resume_service,
    get_resume as get_resume_service,
)

router = APIRouter(prefix="/resume", tags=["resume"])


@router.get("/")
def get_resume(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ResumeResponse:
    return get_resume_service(user_id=user.id, db=db)


@router.post("/")
def create_resume(
    data: ResumeRequest, user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ResumeResponse:
    return create_resume_service(user_id=user.id, data=data, db=db)


@router.put("/")
def update_resume(
    data: ResumeUpdateRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeResponse:
    return update_resume_service(user_id=user.id, data=data, db=db)


# {
#     "user_id": 1,
#     "secure_url": "https://res.cloudinary.com/deadpool8745/raw/upload/v1785073140/career-coach/resumes/stream_mf5vbw",
#     "public_id": "career-coach/resumes/stream_mf5vbw",
#     "bytes": 117622,
#     "original_filename": "VaibhavPanwarFrontend2026 (1) (1) (1).pdf",
#     "content_type": "application/pdf"
# }
