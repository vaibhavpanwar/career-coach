from enum import Enum

from pydantic import BaseModel, Field, HttpUrl


class SkillItem(BaseModel):
    name: str = Field(description="Skill name, e.g. Python, FastAPI")
    category: str | None = Field(
        default=None,
        description="Optional group: language, framework, tool, soft-skill",
    )


class ExperienceItem(BaseModel):
    company: str
    title: str
    start_date: str | None = Field(
        default=None,
        description="Start date as written in resume, e.g. Jan 2022",
    )
    end_date: str | None = Field(
        default=None,
        description="End date as written, or 'Present' if currently working",
    )
    bullets: list[str] = Field(
        default_factory=list,
        description="Achievement / responsibility lines",
    )


class ProjectItem(BaseModel):
    name: str
    public_url: HttpUrl | None = None
    technologies: list[str] = Field(default_factory=list)
    description: str | None = None


class EducationType(str, Enum):
    HIGH_SCHOOL = "high_school"
    DIPLOMA = "diploma"
    BACHELORS = "bachelors"
    MASTERS = "masters"
    PHD = "phd"
    OTHER = "other"


class EducationItem(BaseModel):
    type: EducationType
    institution: str | None = Field(
        default=None,
        description="School / college / university name",
    )
    primary_subject: str | None = Field(
        default=None,
        description="Major / specialization, e.g. Computer Science",
    )
    start_date: str | None = Field(
        default=None,
        description="Start date as written in resume, e.g. Jan 2022",
    )
    end_date: str | None = Field(
        default=None,
        description="End date as written, or 'Present' if ongoing",
    )


class ResumeIntelligence(BaseModel):
    name: str | None = None
    objective: str | None = None
    total_experience_years: float | None = Field(
        default=None,
        description="Total years of professional experience if inferable",
    )
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    hobbies: list[str] = Field(default_factory=list)
