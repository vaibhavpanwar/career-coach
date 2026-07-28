from datetime import datetime
from pydantic import BaseModel, ConfigDict
from typing import Any


class GithubCommitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sha: str
    message: str
    author_name: str | None = None
    author_email: str | None = None
    html_url: str | None = None
    committed_at: datetime | None = None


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
    commits: list[GithubCommitResponse] = []
