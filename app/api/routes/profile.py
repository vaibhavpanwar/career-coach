from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.profile import ProfileRequest, ProfileResponse, ProfileUpdateRequest
from app.services.profile import (
    create_profile as create_profile_service,
    update_profile as update_profile_service,
    get_profile as get_profile_service,
)

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/")
def get_profile(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ProfileResponse:
    return get_profile_service(user_id=user.id, db=db)


@router.post("/")
def create_profile(
    data: ProfileRequest, user=Depends(get_current_user), db: Session = Depends(get_db)
) -> ProfileResponse:
    return create_profile_service(user_id=user.id, data=data, db=db)


@router.put("/")
def update_profile(
    data: ProfileUpdateRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return update_profile_service(user_id=user.id, data=data, db=db)
