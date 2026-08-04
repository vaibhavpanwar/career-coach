from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Profile
from app.schemas.profile import ProfileRequest, ProfileResponse, ProfileUpdateRequest


def _to_response(profile: Profile) -> ProfileResponse:
    return ProfileResponse.model_validate(profile)


def update_profile(
    user_id: int, data: ProfileUpdateRequest, db: Session
) -> ProfileResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if not profile:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Profile not created yet",
        )
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return _to_response(profile)


def create_profile(user_id: int, data: ProfileRequest, db: Session):
    exists = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if exists:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Profile already exists for user, try updating",
        )
    profile = Profile(user_id=user_id, **data.model_dump())

    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _to_response(profile)


def get_profile(user_id: int, db: Session):

    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))

    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Profile not created yet")
    return _to_response(profile)
