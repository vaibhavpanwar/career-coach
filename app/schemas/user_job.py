from datetime import datetime

from pydantic import BaseModel, HttpUrl


class JSearchJobResponse(BaseModel):
    id: str
