from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_PROFILE_SHORT_TEXT_MAX = 255
_PROFILE_FIELD_HINT = (
    "Use a short value (max 255 characters), not a resume summary or objective."
)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(None, max_length=_PROFILE_SHORT_TEXT_MAX)
    experience_years: int | None = None
    current_role: str | None = Field(None, max_length=_PROFILE_SHORT_TEXT_MAX)
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    salary_expectation: int | None = None
    target_role: str | None = Field(
        None,
        max_length=_PROFILE_SHORT_TEXT_MAX,
        description="Short target job title, e.g. Senior Frontend Developer",
    )
    country: str | None = Field(None, max_length=2)
    timezone: str | None = Field(None, max_length=64)
    job_search_prefs: dict[str, Any] | None = None

    @field_validator("full_name", "current_role", "target_role", mode="before")
    @classmethod
    def _validate_short_text(cls, value: str | None, info) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        if len(value) > _PROFILE_SHORT_TEXT_MAX:
            raise ValueError(
                f"{info.field_name} is too long ({len(value)} chars). "
                f"{_PROFILE_FIELD_HINT}"
            )
        return value


class ProfileRequest(BaseModel):
    full_name: str = Field(max_length=_PROFILE_SHORT_TEXT_MAX)
    experience_years: int
    current_role: str = Field(max_length=_PROFILE_SHORT_TEXT_MAX)
    preferred_roles: list[str]
    preferred_locations: list[str]
    salary_expectation: int
    target_role: str | None = Field(
        None,
        max_length=_PROFILE_SHORT_TEXT_MAX,
        description="Short target job title, e.g. Senior Frontend Developer",
    )
    country: str | None = Field(None, max_length=2)
    timezone: str | None = Field(None, max_length=64)
    job_search_prefs: dict[str, Any] | None = None

    @field_validator("full_name", "current_role", "target_role", mode="before")
    @classmethod
    def _validate_short_text(cls, value: str | None, info) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        if len(value) > _PROFILE_SHORT_TEXT_MAX:
            raise ValueError(
                f"{info.field_name} is too long ({len(value)} chars). "
                f"{_PROFILE_FIELD_HINT}"
            )
        return value


class ProfileResponse(ProfileRequest):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    inferred_from_resume: bool = False
