from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GithubConnectResponse(BaseModel):
    authorize_url: str


class GithubStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    connected: bool
    username: str | None = None
    avatar: str | None = None
    github_user_id: str | None = None
    connected_at: datetime | None = None
    last_synced_at: datetime | None = None
    revoked_at: datetime | None = None
