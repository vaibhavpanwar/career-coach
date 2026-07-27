from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.github_api import list_repos
from app.models import GithubConnection, GithubRepo
from app.schemas.github_repo import GithubRepoResponse


def _parse_github_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def sync_repos(user_id: int, db: Session) -> dict:
    gh_connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if not gh_connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Github not connected",
        )

    remote_repos = list_repos(access_token=gh_connection.access_token)
    synced = 0

    try:
        for repo in remote_repos:
            github_repo_id = repo["id"]

            existing = db.scalar(
                select(GithubRepo).where(
                    GithubRepo.user_id == user_id,
                    GithubRepo.github_repo_id == github_repo_id,
                )
            )

            if existing is None:
                existing = GithubRepo(
                    user_id=user_id,
                    github_repo_id=github_repo_id,
                )
                db.add(existing)

            existing.name = repo["name"]
            existing.full_name = repo["full_name"]
            existing.html_url = repo["html_url"]
            existing.description = repo.get("description")
            existing.language = repo.get("language")
            existing.stars = repo.get("stargazers_count") or 0
            existing.forks = repo.get("forks_count") or 0
            existing.is_private = bool(repo.get("private"))
            existing.pushed_at = _parse_github_datetime(repo.get("pushed_at"))

            synced += 1

        db.commit()
        return {"synced": synced}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Something went wrong while syncing repos: {e}",
        )


def list_user_repos(user_id: int, db: Session) -> list[GithubRepoResponse]:
    repos = db.scalars(select(GithubRepo).where(GithubRepo.user_id == user_id)).all()

    return [GithubRepoResponse.model_validate(repo) for repo in repos]
