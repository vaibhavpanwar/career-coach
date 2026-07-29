from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.user_job import JSearchJobResponse
from app.services.user_job import (
    fetch_user_jobs as fetch_user_jobs_service,
)

router = APIRouter(prefix="/user-jobs", tags=["user-jobs"])


@router.get("/")
def fetch_user_jobs(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> JSearchJobResponse:
    return fetch_user_jobs_service(user_id=user.id, db=db)
