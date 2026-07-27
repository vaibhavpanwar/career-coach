from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.ai import extract_structured
from app.helpers.cloudinary_upload import upload_resume_pdf_bytes
from app.helpers.pdf import extract_pdf_text_from_bytes
from app.models import Resume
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


def create_resume(user_id: int, file: UploadFile, db: Session):
    content_type = (file.content_type or "").lower()
    filename = file.filename or f"{user_id}_resume.pdf"

    if content_type not in {"application/pdf"} or not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF resumes are allowed",
        )

    exists = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if exists:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Resume already exists for user, try updating",
        )
    data = file.file.read()

    extracted_text = extract_pdf_text_from_bytes(data)
    uploaded_file = upload_resume_pdf_bytes(data, filename)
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


def analyze_resume(user_id: int, force: bool, db: Session) -> ResumeIntelligence:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume or not resume.extracted_text:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Resume not created yet or is not valid",
        )
    if not force and resume.intelligence:
        return ResumeIntelligence.model_validate(resume.intelligence)
    SYSTEM_PROMPT = """
    You are a resume data extractor.
    Rules:
    - Extract ONLY facts explicitly present in the resume text.
    - Do NOT invent, guess, or embellish anything.
    - If a field is missing or unclear, use null / empty list.
    - Do NOT rewrite bullets to sound better — keep meaning close to the original.
    - Do NOT infer skills that are not clearly stated.
    - Do NOT invent projects, companies, dates, education, or hobbies.
    - Dates: copy as written in the resume (e.g. 01/2025, Present).
    - total_experience_years: only set if clearly inferable from the text; otherwise null.
    - objective: only if a summary/objective section exists; otherwise null. Do not write a new one.
    - Return data matching the given schema exactly.
    """

    USER_PROMPT = f"""
    Extract structured resume data from the text below.
    Resume text:
    ---
    {resume.extracted_text}
    ---
    

    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT},
    ]

    try:
        res = extract_structured(messages=messages, response_model=ResumeIntelligence)
        resume.intelligence = res.model_dump(mode="json")

        db.commit()
        db.refresh(resume)

        return res
    except Exception as e:
        db.rollback()

        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(f"Something went wrong while analyzing resume: {str(e)}"),
        )
