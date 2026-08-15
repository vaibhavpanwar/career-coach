import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth.deps import bearer_scheme
from app.auth.jwt import decode_access_token
from app.database.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.admin import AdminResponse

ADMIN_SCOPE = "admin"


def get_current_admin(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminResponse:
    token = creds.credentials
    try:
        payload = decode_access_token(token)
        if payload.get("scope") != ADMIN_SCOPE:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid Token")
        admin_id = payload.get("sub")
        if admin_id is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid Token")
        admin = db.get(AdminUser, int(admin_id))
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid Token")

    if admin is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Admin not found")

    return AdminResponse(id=admin.id, email=admin.email)
