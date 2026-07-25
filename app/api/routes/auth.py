from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.auth import AuthRequest
from app.services.auth import login as login_service, register as register_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register")
def register(data: AuthRequest, db: Session = Depends(get_db)):
    return register_service(data, db)


@router.post("/login")
def login(data: AuthRequest, db: Session = Depends(get_db)):
    return login_service(data, db)


@router.get("/me")
def me(current_user=Depends(get_current_user)):
    return current_user
