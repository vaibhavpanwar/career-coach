from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class AdminAuthRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=5)


class AdminResponse(BaseModel):
    id: int
    email: str


class AdminOverviewResponse(BaseModel):
    users_total: int
    users_today: int
    users_last_7_days: int
    resumes_uploaded: int
    resumes_analyzed: int
    mentor_conversations: int
    mentor_messages: int
    llm_calls_total: int
    llm_spend_today_usd: Decimal
    llm_spend_all_time_usd: Decimal
    llm_errors: int
    user_jobs_saved: int
    background_jobs: dict[str, int]
    github_connected_users: int


class AdminUserSummary(BaseModel):
    id: int
    email: str
    created_at: datetime
    has_profile: bool
    has_resume: bool
    resume_analyzed: bool
    mentor_conversations: int
    mentor_messages: int
    saved_jobs: int
    llm_calls: int
    llm_spend_usd: Decimal
    last_activity_at: datetime | None


class AdminUsersResponse(BaseModel):
    items: list[AdminUserSummary]
    total: int
    page: int
    page_size: int


class AdminProfileSummary(BaseModel):
    full_name: str | None
    current_role: str | None
    experience_years: int | None


class AdminResumeSummary(BaseModel):
    original_filename: str
    analyzed: bool
    created_at: datetime


class AdminMentorSummary(BaseModel):
    conversations: int
    messages: int
    total_cost_usd: Decimal


class AdminLlmFeatureSummary(BaseModel):
    feature: str
    calls: int
    spend_usd: Decimal


class AdminRecentLlmCall(BaseModel):
    id: int
    feature: str
    model: str
    cost_usd: Decimal | None
    status: str
    created_at: datetime


class AdminBackgroundJobSummary(BaseModel):
    total: int
    by_status: dict[str, int]


class AdminUserDetailResponse(BaseModel):
    id: int
    email: str
    created_at: datetime
    profile: AdminProfileSummary | None
    resume: AdminResumeSummary | None
    mentor: AdminMentorSummary
    llm_by_feature: list[AdminLlmFeatureSummary]
    recent_llm_calls: list[AdminRecentLlmCall]
    background_jobs: AdminBackgroundJobSummary


class AdminLlmFeatureBreakdown(BaseModel):
    feature: str
    calls: int
    prompt_tokens: int
    completion_tokens: int
    spend_usd: Decimal


class AdminLlmModelBreakdown(BaseModel):
    model: str
    calls: int
    spend_usd: Decimal


class AdminLlmDailyPoint(BaseModel):
    date: date
    calls: int
    spend_usd: Decimal


class AdminTopSpender(BaseModel):
    user_id: int
    email: str
    spend_usd: Decimal


class AdminLlmSummaryResponse(BaseModel):
    from_date: date
    to_date: date
    total_calls: int
    prompt_tokens: int
    completion_tokens: int
    spend_usd: Decimal
    error_rate: float
    by_feature: list[AdminLlmFeatureBreakdown]
    by_model: list[AdminLlmModelBreakdown]
    daily: list[AdminLlmDailyPoint]
    top_spenders: list[AdminTopSpender]
    uncosted_calls: int


class AdminLlmCallRow(BaseModel):
    id: int
    user_id: int | None
    user_email: str | None
    feature: str
    prompt_version: str | None
    model: str
    status: str
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_usd: Decimal | None
    latency_ms: int | None
    created_at: datetime


class AdminLlmCallsResponse(BaseModel):
    items: list[AdminLlmCallRow]
    total: int
    page: int
    page_size: int


ActivityType = Literal[
    "user_signup",
    "resume_upload",
    "mentor_conversation",
    "background_job_failed",
]


class AdminActivityItem(BaseModel):
    type: ActivityType
    user_id: int
    email: str
    created_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class AdminActivityResponse(BaseModel):
    items: list[AdminActivityItem]


class AdminMentorConversationRow(BaseModel):
    id: int
    title: str | None
    message_count: int
    total_cost_usd: Decimal
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class AdminMentorConversationsResponse(BaseModel):
    items: list[AdminMentorConversationRow]
    total: int
    page: int
    page_size: int


class AdminMentorMessageRow(BaseModel):
    id: int
    role: str
    content: str
    tools_used: list[str] | None
    model: str | None
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: Decimal | None
    latency_ms: int | None
    finish_reason: str | None
    created_at: datetime


class AdminMentorMessagesResponse(BaseModel):
    conversation_id: int
    items: list[AdminMentorMessageRow]
    total: int
    page: int
    page_size: int


class AdminGithubConnectionSummary(BaseModel):
    github_username: str
    github_avatar: str | None
    connected_at: datetime
    last_synced_at: datetime | None
    revoked_at: datetime | None


class AdminGithubRepoRow(BaseModel):
    id: int
    name: str
    full_name: str
    html_url: str
    description: str | None
    language: str | None
    stars: int
    forks: int
    is_private: bool
    is_fork: bool
    skills_extracted_at: datetime | None
    commit_count: int
    created_at: datetime


class AdminUserGithubResponse(BaseModel):
    connected: bool
    connection: AdminGithubConnectionSummary | None
    repos: list[AdminGithubRepoRow]


class AdminUserCareerMemoryResponse(BaseModel):
    updated_at: datetime
    sources: dict[str, Any] | None
    memory: dict[str, Any] | None


class AdminUserResumeIntelligenceResponse(BaseModel):
    original_filename: str
    analyzed_at: datetime
    intelligence: dict[str, Any]


class AdminEvaluatedJobRow(BaseModel):
    id: int
    external_job_id: str
    title: str
    employer_name: str | None
    location: str | None
    status: str
    match_score: int | None
    match_summary: str | None
    missing_skills: list[Any] | None
    overlap_score: Decimal | None
    evaluation_model: str | None
    evaluated_at: datetime | None
    created_at: datetime


class AdminUserJobsResponse(BaseModel):
    items: list[AdminEvaluatedJobRow]
    total: int
    page: int
    page_size: int
    evaluated_only: bool
