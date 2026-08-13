from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.github_oauth import GithubConnectResponse, GithubStatusResponse
from app.services.github_oauth import (
    get_connect_url,
    get_connection_status,
    handle_callback,
)

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/connect", response_model=GithubConnectResponse)
def connect_github(user=Depends(get_current_user)):
    return GithubConnectResponse(authorize_url=get_connect_url(user.id))


@router.get("/status", response_model=GithubStatusResponse)
def github_status(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_connection_status(user_id=user.id, db=db)


@router.get("/callback")
def github_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    return handle_callback(code=code, state=state, db=db)
