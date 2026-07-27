from datetime import datetime
from pydantic import BaseModel, ConfigDict
from typing import Any


class GithubRepoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    github_repo_id: int

    name: str
    full_name: str
    html_url: str

    description: str | None = None
    language: str | None = None

    stars: int
    forks: int
    is_private: bool

    pushed_at: datetime | None = None

    languages: dict[str, Any] | None = None
    readme_text: str | None = None

    created_at: datetime
    updated_at: datetime
