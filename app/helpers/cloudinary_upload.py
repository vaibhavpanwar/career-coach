import re

import cloudinary
import cloudinary.api
import cloudinary.uploader
import httpx
from cloudinary import utils as cloudinary_utils
from cloudinary.exceptions import NotFound
from fastapi import HTTPException, status

from app.core.config import settings

_RAW_PUBLIC_ID_RE = re.compile(
    r"/(?:image|raw|video)/upload/(?:v\d+/)?(.+?)(?:\?.*)?$"
)


class ResumeStorageFileNotFoundError(Exception):
    """Raised when the resume blob no longer exists in Cloudinary."""


def public_id_from_secure_url(url: str) -> str | None:
    match = _RAW_PUBLIC_ID_RE.search(url)
    if not match:
        return None
    return match.group(1)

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


def fetch_raw_file_bytes(storage_path: str) -> bytes:
    """Download a raw Cloudinary asset, resolving stale versioned URLs when possible."""
    urls: list[str] = []
    public_id = public_id_from_secure_url(storage_path)

    if public_id:
        try:
            meta = cloudinary.api.resource(public_id, resource_type="raw")
            urls.append(meta["secure_url"])
        except NotFound as exc:
            raise ResumeStorageFileNotFoundError(
                f"Resume file missing in Cloudinary (public_id={public_id!r})"
            ) from exc
        urls.append(
            cloudinary_utils.cloudinary_url(
                public_id,
                resource_type="raw",
                secure=True,
            )
        )

    urls.append(storage_path)

    seen: set[str] = set()
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        for url in urls:
            if url in seen:
                continue
            seen.add(url)
            response = client.get(url)
            if response.status_code == 200:
                return response.content
            if response.status_code == 404:
                continue
            response.raise_for_status()

    raise ResumeStorageFileNotFoundError(
        "Resume file missing in Cloudinary (all delivery URLs returned 404)"
    )
