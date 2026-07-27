from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.services.github_oauth import (
    get_connect_url,
    handle_callback,
)

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/connect")
def connect_github(user=Depends(get_current_user)):
    return {"authorize_url": get_connect_url(user.id)}


@router.get("/callback")
def github_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    return handle_callback(code=code, state=state, db=db)
