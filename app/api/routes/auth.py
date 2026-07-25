from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import create_access_token
from app.auth.password import hash_password
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import AuthRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register")
def register(data: AuthRequest, db: Session = Depends(get_db)):
    user_exists = db.scalar(select(User).where(User.email == data.email))
    if user_exists:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )
    user = User(email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(str(user.id)))
