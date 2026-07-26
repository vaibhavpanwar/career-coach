from pydantic import BaseModel


class ResumeUpdateRequest(BaseModel):
    original_filename: str | None = None
    storage_path: str | None = None
    content_type: str | None = None
    file_size: int | None = None
    extracted_text: list[str] | None = None


class ResumeRequest(BaseModel):
    original_filename: str
    storage_path: str
    content_type: str
    file_size: int
    extracted_text: list[str]


class ResumeResponse(ResumeRequest):
    id: int
    user_id: int
