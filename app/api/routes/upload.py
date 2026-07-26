from fastapi import APIRouter, Depends

from app.auth.deps import get_current_user


router = APIRouter(prefix="/upload", tags=["auth"])


@router.get("/")
def me(current_user=Depends(get_current_user)):
    return current_user
