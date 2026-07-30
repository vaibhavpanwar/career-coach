from pydantic import BaseModel, Field


class MentorChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class MentorChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = Field(default_factory=list)
