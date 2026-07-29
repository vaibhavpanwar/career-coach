from pydantic import BaseModel, ConfigDict, Field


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
    job_salary_period: str | None = None


class JSearchData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    jobs: list[JSearchJob] = Field(default_factory=list)
    cursor: str | None = None


class JSearchJobResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str
    request_id: str | None = None
    data: JSearchData
