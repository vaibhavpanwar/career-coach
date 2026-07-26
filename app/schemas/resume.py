from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class ResumeUpdateRequest(BaseModel):
    original_filename: str | None = None
    storage_path: HttpUrl | None = None
    content_type: str | None = None
    file_size: int | None = None
    extracted_text: str | None = None


class ResumeRequest(BaseModel):
    original_filename: str
    storage_path: HttpUrl
    content_type: str = "application/pdf"
    file_size: int = Field(gt=0)
    extracted_text: str | None = None


class ResumeResponse(BaseModel):
    id: int
    user_id: int
    original_filename: str
    storage_path: str
    content_type: str | None = None
    file_size: int | None = None
    extracted_text: str | None = None
    created_at: datetime
