from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Resume
from app.schemas.resume import ResumeRequest, ResumeResponse, ResumeUpdateRequest


def _to_response(resume: Resume) -> ResumeResponse:
    return ResumeResponse(
        original_filename=resume.original_filename,
        storage_path=resume.storage_path,
        content_type=resume.content_type,
        file_size=resume.file_size,
        extracted_text=resume.extracted_text,
        created_at=resume.created_at,
        id=resume.id,
        user_id=resume.user_id,
    )


def update_resume(
    user_id: int, data: ResumeUpdateRequest, db: Session
) -> ResumeResponse:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Resume not created yet",
        )
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(resume, field, value)

    db.commit()
    db.refresh(resume)
    return _to_response(resume)


def create_resume(user_id: int, data: ResumeRequest, db: Session):
    exists = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if exists:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Resume already exists for user, try updating",
        )
    resume = Resume(
        original_filename=data.original_filename,
        storage_path=data.storage_path,
        content_type=data.content_type,
        file_size=data.file_size,
        extracted_text=data.extracted_text,
        user_id=user_id,
    )

    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _to_response(resume)


def get_resume(user_id: int, db: Session):

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))

    if not resume:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not created yet")
    return _to_response(resume)
