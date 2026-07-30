from pydantic import BaseModel, ConfigDict


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = None
    experience_years: int | None = None
    current_role: str | None = None
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    salary_expectation: int | None = None


class ProfileRequest(BaseModel):
    full_name: str
    experience_years: int
    current_role: str
    preferred_roles: list[str]
    preferred_locations: list[str]
    salary_expectation: int


class ProfileResponse(ProfileRequest):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
