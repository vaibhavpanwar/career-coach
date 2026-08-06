from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models.mentor import MessageRole


class ContextRefType(StrEnum):
    GITHUB_REPO = "github_repo"
    USER_JOB = "user_job"
    RESUME = "resume"
    CAREER_MEMORY = "career_memory"


class ContextRef(BaseModel):
    type: ContextRefType
    id: int | None = (
        None  # required for github_repo / user_job; null for resume / career_memory
    )


class MentorChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    context_refs: list[ContextRef] = Field(default_factory=list, max_length=3)


class MentorChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = Field(default_factory=list)
    attachments: list[dict] | None = None
    # observability (turn totals)

    model: str | None = None
    prompt_version: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: Decimal | None = None
    latency_ms: int | None = None
    finish_reason: str | None = None  # stop | tool_limit | error


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: MessageRole
    content: str
    tools_used: list[str] | None = None
    created_at: datetime
    attachments: list[dict] | None = None

    # Observability
    model: str | None = None
    prompt_version: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: Decimal | None = None
    latency_ms: int | None = None
    finish_reason: str | None = None  # stop | tool_limit | error


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []
