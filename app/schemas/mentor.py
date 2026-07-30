from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.mentor import MessageRole


class MentorChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class MentorChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = Field(default_factory=list)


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


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []
