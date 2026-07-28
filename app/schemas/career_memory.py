from pydantic import BaseModel


class CareerMemoryData(BaseModel):
    skills: list[str] = []
    strengths: list[str] = []
    weaknesses: list[str] = []
    goals: list[str] = []
    interests: list[str] = []
    recommended_roles: list[str] = []
    growth_areas: list[str] = []
    summary: str | None = None
