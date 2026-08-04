from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.helpers.crypto import get_github_access_token
from app.helpers.github_api import (
    fetch_repo_file,
    fetch_repo_languages,
    fetch_repo_readme,
    list_repo_commits,
    list_repos,
)
from app.helpers.manifests import parse_package_json
from app.models import GithubCommit, GithubConnection, GithubRepo
from app.schemas.github_repo import GithubRepoResponse


def _parse_github_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _upsert_commits(
    db: Session,
    *,
    repo_row: GithubRepo,
    access_token: str,
) -> int:
    remote = list_repo_commits(access_token, repo_row.full_name)
    count = 0
    for item in remote:
        sha = item["sha"]
        commit_block = item.get("commit") or {}
        author = commit_block.get("author") or {}
        existing = db.scalar(
            select(GithubCommit).where(
                GithubCommit.repo_id == repo_row.id,
                GithubCommit.sha == sha,
            )
        )
        if existing is None:
            existing = GithubCommit(repo_id=repo_row.id, sha=sha)
            db.add(existing)
        existing.message = (commit_block.get("message") or "")[:10000]
        existing.author_name = author.get("name")
        existing.author_email = author.get("email")
        existing.html_url = item.get("html_url")
        existing.committed_at = _parse_github_datetime(author.get("date"))
        count += 1
    return count


def sync_repos(user_id: int, db: Session) -> dict:
    gh_connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if not gh_connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Github not connected",
        )

    token = get_github_access_token(gh_connection)

    synced_repos = 0
    synced_commits = 0

    try:
        remote_repos = list_repos(access_token=token)

        for repo in remote_repos:
            github_repo_id = repo["id"]
            repo_name = repo["full_name"]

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
                    name=repo["name"],
                    full_name=repo["full_name"],
                    html_url=repo["html_url"],
                )
                db.add(existing)
                db.flush()

            existing.name = repo["name"]
            existing.full_name = repo["full_name"]
            existing.html_url = repo["html_url"]
            existing.description = repo.get("description")
            existing.language = repo.get("language")
            existing.stars = repo.get("stargazers_count") or 0
            existing.forks = repo.get("forks_count") or 0
            existing.is_private = bool(repo.get("private"))
            existing.pushed_at = _parse_github_datetime(repo.get("pushed_at"))
            existing.is_fork = bool(repo.get("fork"))
            existing.size_kb = repo.get("size")
            existing.topics = repo.get("topics") or []
            existing.default_branch = repo.get("default_branch")

            # fetching language repo wise
            existing.languages = fetch_repo_languages(token, repo_name)
            existing.readme_text = fetch_repo_readme(token, repo_name)
            synced_commits += _upsert_commits(db, repo_row=existing, access_token=token)

            manifests: dict = {}
            raw_pkg = fetch_repo_file(token, repo_name, "package.json")
            if raw_pkg:
                parsed = parse_package_json(raw_pkg)
                if parsed:
                    manifests["package.json"] = parsed
            existing.manifests = manifests or None

            synced_repos += 1

        gh_connection.last_synced_at = datetime.now(timezone.utc)

        db.commit()
        return {
            "synced_repos": synced_repos,
            "synced_commits": synced_commits,
        }

    except HTTPException as e:
        if e.status_code == 401:
            gh_connection.revoked_at = datetime.now(timezone.utc)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="GitHub token revoked. Reconnect your account.",
            )
        raise

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Something went wrong while syncing repos: {e}",
        )


def list_user_repos(
    user_id: int, db: Session, *, with_commits: bool = False
) -> list[GithubRepoResponse]:
    stmt = select(GithubRepo).where(GithubRepo.user_id == user_id)
    if with_commits:
        stmt = stmt.options(selectinload(GithubRepo.commits))

    repos = db.scalars(stmt).all()

    return [GithubRepoResponse.model_validate(repo) for repo in repos]
