from fastapi import HTTPException, status
from sqlalchemy import exc, select
from sqlalchemy.orm import Session

from app.models import Profile
from app.schemas.profile import ProfileRequest, ProfileResponse


def create_profile(user_id: int, data: ProfileRequest, db: Session):
    exists = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if exists:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Profile already exists for user, try updating",
        )
    profile = Profile(
        full_name=data.full_name,
        experience_years=data.experience_years,
        current_role=data.current_role,
        preferred_roles=data.preferred_roles,
        preferred_locations=data.preferred_locations,
        salary_expectation=data.salary_expectation,
        user_id=user_id,
    )

    try:
        db.add(profile)
        db.commit()
        db.refresh(profile)
        return ProfileResponse(
            id=profile.id,
            full_name=profile.full_name,
            experience_years=profile.experience_years,
            current_role=profile.current_role,
            preferred_roles=profile.preferred_roles,
            preferred_locations=profile.preferred_locations,
            salary_expectation=profile.salary_expectation,
            user_id=profile.user_id,
        )
    except TypeError:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR)


def get_profile(user_id: int, db: Session):
    try:
        profile = db.scalar(select(Profile).where(Profile.user_id == user_id))

        if not profile:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, detail="Profile not created yet"
            )
        return ProfileResponse(
            id=profile.id,
            full_name=profile.full_name,
            experience_years=profile.experience_years,
            current_role=profile.current_role,
            preferred_roles=profile.preferred_roles,
            preferred_locations=profile.preferred_locations,
            salary_expectation=profile.salary_expectation,
            user_id=profile.user_id,
        )
    except TypeError:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR)
