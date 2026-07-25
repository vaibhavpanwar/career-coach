from pydantic import BaseModel


class ProfileRequest(BaseModel):
    full_name: str
    experience_years: int
    current_role: str
    preferred_roles: list[str]
    preferred_locations: list[str]
    salary_expectation: int


class ProfileResponse(ProfileRequest):
    id: int
    user_id: int
