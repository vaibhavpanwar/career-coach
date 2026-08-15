from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.admin_deps import get_current_admin
from app.database.session import get_db
from app.schemas.admin import AdminAuthRequest, AdminResponse
from app.schemas.auth import TokenResponse
from app.services.admin_auth import login as admin_login_service

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])


@router.post("/login")
def login(data: AdminAuthRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return admin_login_service(data, db)


@router.get("/me")
def me(admin: AdminResponse = Depends(get_current_admin)) -> AdminResponse:
    return admin
