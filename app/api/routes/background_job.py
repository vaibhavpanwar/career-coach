from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.background_job import BackgroundJobResponse
from app.services.background_job import get_job, get_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
def get_background_jobs(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BackgroundJobResponse]:
    return get_jobs(
        db,
        user_id=user.id,
    )


@router.get("/{job_id}")
def get_background_job(
    job_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    return get_job(db, user_id=user.id, job_id=job_id)
