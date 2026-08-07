from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from starlette.status import HTTP_202_ACCEPTED

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.helpers.queue import enqueue_github_sync
from app.schemas.background_job import BackgroundJobResponse
from app.services.background_job import KIND_GITHUB_SYNC, start_job
from app.services.github_repo import (
    list_user_repos as list_user_repos_service,
)

router = APIRouter(prefix="/github", tags=["github"])


@router.post("/sync", status_code=HTTP_202_ACCEPTED)
def sync_repos(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = start_job(
        db,
        user_id=user.id,
        kind=KIND_GITHUB_SYNC,
        enqueue=enqueue_github_sync,
    )
    return BackgroundJobResponse.model_validate(job)


@router.get("/repos")
def list_user_repos(
    with_commits: bool = Query(False),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_repos_service(user_id=user.id, db=db, with_commits=with_commits)
