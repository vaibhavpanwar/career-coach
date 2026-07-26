from fastapi import APIRouter, Depends, File, UploadFile

from app.auth.deps import get_current_user
from app.core.cloudinary import upload_resume_pdf


router = APIRouter(prefix="/upload", tags=["auth"])


@router.post("/")
def upload_resume(
    file: UploadFile = File(...),
    user=Depends(get_current_user),
):
    result = upload_resume_pdf(file)
    return {
        "user_id": user.id,
        **result,
    }
