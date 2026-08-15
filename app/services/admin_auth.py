from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import create_access_token
from app.auth.password import verify_password
from app.core.rate_limit import limiter
from app.models.admin_user import AdminUser
from app.schemas.admin import AdminAuthRequest
from app.schemas.auth import TokenResponse

ADMIN_LOGIN_RATE_LIMIT = 10


def login(data: AdminAuthRequest, db: Session) -> TokenResponse:
    limiter.check(f"admin_login:{data.email}", limit=ADMIN_LOGIN_RATE_LIMIT)

    admin = db.scalar(select(AdminUser).where(AdminUser.email == data.email))
    if not admin or not verify_password(
        hashed=admin.hashed_password, plain=data.password
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return TokenResponse(
        access_token=create_access_token(str(admin.id), scope="admin")
    )
