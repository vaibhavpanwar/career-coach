import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
    secure=True,
)

ALLOWED_CONTENT_TYPES = {"application/pdf"}


def upload_resume_pdf(
    file: UploadFile,
    *,
    folder: str = "career-coach/resumes",
) -> dict:
    """Upload a PDF resume to Cloudinary. Returns meta for DB storage."""
    filename = (file.filename or "").lower()
    if file.content_type not in ALLOWED_CONTENT_TYPES or not filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF resumes are allowed",
        )

    result = cloudinary.uploader.upload(
        file.file,
        resource_type="raw",
        folder=folder,
        use_filename=True,
        unique_filename=True,
    )

    return {
        "secure_url": result["secure_url"],
        "public_id": result["public_id"],
        "bytes": result.get("bytes"),
        "original_filename": file.filename,
        "content_type": file.content_type or "application/pdf",
    }
