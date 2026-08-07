from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, computed_field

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
    context_tokens: int | None = None
    context_limit: int | None = None
    context_remaining: int | None = None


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
    context_tokens: int | None = None
    context_limit: int | None = None

    @computed_field
    @property
    def context_remaining(self) -> int | None:
        if self.context_tokens is None or self.context_limit is None:
            return None
        return max(0, self.context_limit - self.context_tokens)


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []


class ContextTypeMeta(BaseModel):
    """Top-level @ menu entry (repo / job / resume / career)."""

    type: ContextRefType
    label: str
    trigger: str  # what user types after @: repo, job, resume, career
    needs_id: bool
    available: bool = True
    count: int | None = None  # for id-based types


class ContextOptionItem(BaseModel):
    """Pickable row after @type — maps 1:1 to ContextRef for send_message."""

    type: ContextRefType
    id: int | None = None
    label: str
    subtitle: str | None = None


class ContextOptionsResponse(BaseModel):
    types: list[ContextTypeMeta]
    options: list[ContextOptionItem] = Field(default_factory=list)
