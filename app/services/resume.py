from typing import Any
import hashlib

import httpx
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import AiFeatures
from app.core.errors import AppError
from app.helpers.ai import extract_structured
from app.helpers.cloudinary_upload import (
    ResumeStorageFileNotFoundError,
    fetch_raw_file_bytes,
    upload_resume_pdf_bytes,
)
from app.helpers.pdf import extract_pdf_text_from_bytes
from app.models import Resume
from app.prompts.prompts import RESUME_EXTRACT, resume_extract_user
from app.schemas.resume import ResumeResponse, ResumeUpdateRequest
from app.schemas.resume_ai import ResumeIntelligence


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


def get_resume(user_id: int, db: Session):

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))

    if not resume:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not created yet")
    return _to_response(resume)


def _inline_content_disposition(filename: str) -> str:
    safe = filename.replace("\\", "\\\\").replace('"', '\\"')
    return f'inline; filename="{safe}"'


def get_resume_file(user_id: int, db: Session) -> tuple[Resume, bytes]:
    """Load resume row and fetch raw bytes from storage_path (Cloudinary URL)."""
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume or not resume.storage_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not created yet")

    try:
        data = fetch_raw_file_bytes(resume.storage_path)
    except ResumeStorageFileNotFoundError as exc:
        raise AppError(
            "Resume file not found in storage. Please re-upload your resume.",
            code="RESUME_FILE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not fetch resume file from storage",
        ) from exc

    return resume, data


def get_resume_file_headers(resume: Resume) -> dict[str, str]:
    media_type = resume.content_type or "application/pdf"
    path_tag = hashlib.sha256(resume.storage_path.encode()).hexdigest()[:16]
    etag = f'W/"resume-{resume.id}-{path_tag}"'
    return {
        "Content-Type": media_type,
        "Content-Disposition": _inline_content_disposition(resume.original_filename),
        "Cache-Control": "private, max-age=3600",
        "ETag": etag,
    }


def create_resume(user_id: int, file: UploadFile, db: Session):
    content_type = (file.content_type or "").lower()
    filename = file.filename or f"{user_id}_resume.pdf"

    if content_type not in {"application/pdf"} or not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF resumes are allowed",
        )

    data = file.file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume file is empty",
        )
    # Soft guard — Cloudinary / parsers choke on huge blobs
    max_bytes = 5 * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume must be 5 MB or smaller",
        )

    extracted_text = extract_pdf_text_from_bytes(data)
    uploaded_file = upload_resume_pdf_bytes(data, filename)

    existing = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if existing:
        # Replace in place so onboarding can recover from a bad first upload
        existing.original_filename = filename
        existing.storage_path = uploaded_file["storage_path"]
        existing.content_type = uploaded_file["content_type"]
        existing.file_size = uploaded_file["file_size"]
        existing.extracted_text = extracted_text or None
        existing.intelligence = None
        db.commit()
        db.refresh(existing)
        return _to_response(existing)

    resume = Resume(
        original_filename=filename,
        storage_path=uploaded_file["storage_path"],
        content_type=uploaded_file["content_type"],
        file_size=uploaded_file["file_size"],
        extracted_text=extracted_text or None,
        user_id=user_id,
    )

    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _to_response(resume)


def update_resume(
    user_id: int, data: ResumeUpdateRequest, db: Session
) -> ResumeResponse:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Resume not created yet",
        )
    payload = data.model_dump(exclude_unset=True)
    if "storage_path" in payload and payload["storage_path"] is not None:
        payload["storage_path"] = str(payload["storage_path"])
    for field, value in payload.items():
        setattr(resume, field, value)

    db.commit()
    db.refresh(resume)
    return _to_response(resume)


def get_cached_intelligence(user_id: int, db: Session) -> ResumeIntelligence | None:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume or not resume.intelligence:
        return None
    return ResumeIntelligence.model_validate(resume.intelligence)


def require_resume_for_analyze(user_id: int, db: Session) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume or not resume.extracted_text:
        raise AppError(
            "Resume not created yet or has no extractable text.",
            code="RESUME_NOT_READY",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return resume


def analyze_resume(user_id: int, force: bool, db: Session) -> dict[str, Any]:
    """Run LLM extract and persist. Returns a small job result payload."""
    resume = require_resume_for_analyze(user_id, db)

    if not force and resume.intelligence:
        intel = ResumeIntelligence.model_validate(resume.intelligence)
        return {
            "cached": True,
            "skills": len(intel.skills or []),
        }

    messages = [
        {"role": "system", "content": RESUME_EXTRACT.system},
        {
            "role": "user",
            "content": resume_extract_user(resume_text=resume.extracted_text),
        },
    ]

    try:
        res = extract_structured(
            messages=messages,
            response_model=ResumeIntelligence,
            feature=AiFeatures.RESUME_EXTRACT,
            user_id=user_id,
            prompt_version=RESUME_EXTRACT.version,
        )
        resume.intelligence = res.model_dump(mode="json")
        db.commit()
        db.refresh(resume)
        return {
            "cached": False,
            "skills": len(res.skills or []),
        }
    except AppError:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise AppError(
            "Something went wrong while analyzing resume.",
            code="RESUME_ANALYZE_FAILED",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details={"reason": str(e)},
            retryable=True,
        ) from e
