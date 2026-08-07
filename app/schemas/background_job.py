from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.background_job import BGJobStatus


class BackgroundJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    status: BGJobStatus
    progress_current: int
    progress_total: int | None
    attempts: int
    result: dict[str, Any] | None
    error: dict[str, Any] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
