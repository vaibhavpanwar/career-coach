from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.services.github_repo import (
    list_user_repos as list_user_repos_service,
    sync_repos as sync_repos_service,
)

router = APIRouter(prefix="/github-repos", tags=["github"])


@router.post("/sync")
def sync_reposa(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return sync_repos_service(user_id=user.id, db=db)


@router.get("/")
def github_callback(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_repos_service(user_id=user.id, db=db)
