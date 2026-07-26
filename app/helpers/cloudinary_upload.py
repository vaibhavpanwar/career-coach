import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, status

from app.core.config import settings

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
    secure=True,
)


def upload_resume_pdf_bytes(
    data: bytes,
    filename: str,
    *,
    folder: str = "career-coach/resumes",
) -> dict:
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF resumes are allowed",
        )
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file",
        )

    result = cloudinary.uploader.upload(
        data,
        resource_type="raw",
        folder=folder,
        filename_override=filename,
        use_filename=True,
        unique_filename=True,
    )

    return {
        "storage_path": result["secure_url"],
        "public_id": result["public_id"],
        "file_size": result.get("bytes") or len(data),
        "filename": filename,
        "content_type": "application/pdf",
    }
