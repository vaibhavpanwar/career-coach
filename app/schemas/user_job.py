from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.models.user_job import JobStatus


class JSearchJob(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_id: str
    job_title: str
    employer_name: str | None = None
    employer_logo: str | None = None

    job_city: str | None = None
    job_state: str | None = None
    job_country: str | None = None
    job_location: str | None = None
    job_is_remote: bool | None = None

    job_description: str | None = None
    job_apply_link: str | None = None
    job_employment_type: str | None = None
    job_posted_at_datetime_utc: str | None = None

    job_min_salary: float | None = None
    job_max_salary: float | None = None
    job_salary_currency: str | None = None
    job_salary_period: str | None = None
    job_offer_expiration_datetime_utc: str | None = None


class JSearchData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    jobs: list[JSearchJob] = Field(default_factory=list)
    cursor: str | None = None


class JSearchJobResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str
    request_id: str | None = None
    data: JSearchData


class JobMatchResult(BaseModel):
    """LLM structured evaluation of one job vs career memory."""

    match_score: int = Field(ge=0, le=100, description="0-100 fit score")
    match_summary: str = Field(description="2-3 sentences why this score")
    missing_skills: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(
        default_factory=list,
        description="Resume or learning improvements",
    )


class RankedJobItem(BaseModel):
    """One feed listing + deterministic Proof Profile overlap."""

    job: JSearchJob
    overlap_score: Decimal
    strong_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    insufficient_description: bool = False


class RankedJobsResponse(BaseModel):
    query: str
    country: str
    role_source: str
    result_count: int
    provider_ms: int | None = None
    is_stale: bool = False
    from_cache: bool = False
    jobs: list[RankedJobItem] = Field(default_factory=list)


class UserJobRequest(BaseModel):
    external_job_id: str
    title: str
    employer_name: str | None = None
    employer_logo: str | None = None
    location: str | None = None
    description: str | None = None
    apply_link: HttpUrl | None = None
    employment_type: str | None = None
    is_remote: bool = False
    applied_at: datetime | None = None


class UserJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    external_job_id: str
    title: str
    employer_name: str | None = None
    employer_logo: str | None = None
    location: str | None = None
    description: str | None = None
    apply_link: str | None = None
    employment_type: str | None = None
    is_remote: bool | None = None
    status: JobStatus

    match_score: int | None = None
    match_summary: str | None = None
    missing_skills: list[str] | None = None
    recommendations: list[str] | None = None
    evaluated_at: datetime | None = None
    overlap_score: Decimal | None = None

    applied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ClosestWorkItem(BaseModel):
    missing_skill: str
    repo_id: int | None = None
    full_name: str | None = None
    html_url: str | None = None
    adjacency: str  # exact | same_category | none
    score: float = 0.0
    effort: str  # weekend | 1-2 weeks | longer | unknown
    bridge_skills: list[str] = Field(default_factory=list)


class JobEvaluationResponse(BaseModel):
    user_job_id: int
    match_score: int
    match_summary: str
    missing_skills: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    cached: bool = False
    input_fingerprint: str
    prompt_version: str
    closest_work: list[ClosestWorkItem] = Field(default_factory=list)


class ResumeBullet(BaseModel):
    text: str
    skill_tags: list[str] = Field(default_factory=list)


class ResumeBulletsResult(BaseModel):
    bullets: list[ResumeBullet] = Field(min_length=1, max_length=5)


class ResumeBulletsResponse(BaseModel):
    user_job_id: int
    bullets: list[ResumeBullet]
    cached: bool = False
    input_fingerprint: str
    prompt_version: str
    stripped_unproven_tags: list[str] = Field(default_factory=list)


class GapPlanStep(BaseModel):
    missing_skill: str
    action: str
    timebox: str
    repo_full_name: str | None = None
    why: str


class GapPlanResult(BaseModel):
    summary: str
    steps: list[GapPlanStep] = Field(min_length=1, max_length=6)


class GapPlanResponse(BaseModel):
    user_job_id: int
    summary: str
    steps: list[GapPlanStep]
    closest_work: list[ClosestWorkItem] = Field(default_factory=list)
    cached: bool = False
    input_fingerprint: str
    prompt_version: str


class GapReportResponse(BaseModel):
    """Full Gap Report: evaluation + bullets + plan in one payload."""

    user_job_id: int
    evaluation: JobEvaluationResponse
    bullets: ResumeBulletsResponse
    gap_plan: GapPlanResponse
    cached: bool = False
