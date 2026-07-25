from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import create_access_token
from app.auth.password import hash_password, verify_password
from app.models import User
from app.schemas.auth import AuthRequest, TokenResponse


def login(data: AuthRequest, db: Session):
    user = db.scalar(select(User).where(User.email == data.email))
    if not user or not verify_password(
        hashed=user.hashed_password, plain=data.password
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(str(user.id)))


def register(data: AuthRequest, db: Session):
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
