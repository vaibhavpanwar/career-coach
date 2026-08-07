from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
import re

from fastapi import HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.orm import Session, selectinload

from app.helpers.crypto import get_github_access_token
from app.helpers.github_api import (
    fetch_repo_file,
    fetch_repo_languages,
    fetch_repo_readme,
    list_repo_commits,
    list_repos,
)
from app.helpers.manifests import collect_repo_manifests, iter_manifest_packages
from app.helpers.skill_resolve import resolve_alias
from app.models import GithubCommit, GithubConnection, GithubRepo
from app.models.user_skill import RepoSkill
from app.schemas.github_repo import GithubRepoResponse


_DESC_SKIP = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "for",
    "to",
    "of",
    "in",
    "on",
    "with",
    "is",
    "are",
    "as",
    "by",
    "from",
    "at",
    "it",
    "this",
    "that",
    "app",
    "apps",
    "api",
    "web",
    "code",
    "project",
    "tool",
    "tools",
    "simple",
    "mini",
    "demo",
    "test",
    "my",
    "using",
    "based",
    "c",
    "r",
    "go",
    "ai",
    "ml",
    "os",
    "ci",
    "cd",
    "ui",
    "ux",
}


def _prune_repo_skills(
    db: Session,
    *,
    repo_id: int,
    source: str,
    keep_skill_ids: set[int],
) -> None:
    """Delete rows for this repo+source whose skill is no longer signaled."""
    stmt = delete(RepoSkill).where(
        RepoSkill.repo_id == repo_id,
        RepoSkill.source == source,
    )
    if keep_skill_ids:
        stmt = stmt.where(RepoSkill.skill_id.not_in(keep_skill_ids))
    db.execute(stmt)


def _description_to_repo_skills(
    description: str | None,
    db: Session,
    repo_id: int,
):
    """
    Cheap match: split description into tokens / simple phrases,
    resolve each against aliases. Avoids full substring scan noise.
    """
    if not description or not description.strip():
        _prune_repo_skills(
            db,
            repo_id=repo_id,
            source="description",
            keep_skill_ids=set(),
        )
        return
    text = description.strip().lower()
    # tokens: words + keep things like next.js / c++
    tokens = set(re.findall(r"[a-z0-9][a-z0-9.+#/-]*", text))
    # also try 2-word phrases for "react native", "node.js" style
    words = re.findall(r"[a-z0-9.+#/-]+", text)
    for i in range(len(words) - 1):
        tokens.add(f"{words[i]} {words[i + 1]}")
    by_skill: dict[int, str] = {}
    for token in tokens:
        if token in _DESC_SKIP:
            continue
        if len(token) < 3 and token not in {"c++", "c#"}:
            continue
        skill = resolve_alias(db, token)
        if not skill:
            continue
        by_skill.setdefault(skill.id, token)
    for skill_id, matched in by_skill.items():
        row = db.scalar(
            select(RepoSkill).where(
                RepoSkill.repo_id == repo_id,
                RepoSkill.skill_id == skill_id,
                RepoSkill.source == "description",
            )
        )
        if row is None:
            row = RepoSkill(
                repo_id=repo_id,
                skill_id=skill_id,
                source="description",
            )
            db.add(row)
        row.weight = Decimal("0.400")
        row.detail = {"matched": matched}

    _prune_repo_skills(
        db,
        repo_id=repo_id,
        source="description",
        keep_skill_ids=set(by_skill.keys()),
    )


def _topics_to_repo_skills(
    topics: list | None,
    db: Session,
    repo_id: int,
):
    by_skill: dict[int, str] = {}
    for topic in topics or []:
        if not topic or not str(topic).strip():
            continue
        raw = str(topic).strip()
        skill = resolve_alias(db, raw)
        if not skill:
            continue
        by_skill.setdefault(skill.id, raw.lower())

    for skill_id, topic in by_skill.items():
        row = db.scalar(
            select(RepoSkill).where(
                RepoSkill.repo_id == repo_id,
                RepoSkill.skill_id == skill_id,
                RepoSkill.source == "topics",
            )
        )
        if row is None:
            row = RepoSkill(
                repo_id=repo_id,
                skill_id=skill_id,
                source="topics",
            )
            db.add(row)
        row.weight = Decimal("0.550")
        row.detail = {"topic": topic}

    _prune_repo_skills(
        db,
        repo_id=repo_id,
        source="topics",
        keep_skill_ids=set(by_skill.keys()),
    )


def _manifests_to_repo_skills(manifests: dict, db: Session, repo_id: int):
    # Same skill can appear from multiple packages/files in one pass.
    # Dedupe by skill_id so we never double-INSERT before flush.
    by_skill: dict[int, tuple[str, str]] = {}
    for name, filename in iter_manifest_packages(manifests):
        skill = resolve_alias(db, name)
        if not skill:
            continue
        by_skill.setdefault(skill.id, (name, filename))

    for skill_id, (name, filename) in by_skill.items():
        row = db.scalar(
            select(RepoSkill).where(
                RepoSkill.repo_id == repo_id,
                RepoSkill.skill_id == skill_id,
                RepoSkill.source == "manifest",
            )
        )
        if row is None:
            row = RepoSkill(
                repo_id=repo_id,
                skill_id=skill_id,
                source="manifest",
            )
            db.add(row)
        row.weight = Decimal("0.900")
        row.detail = {"package": name, "file": filename}

    _prune_repo_skills(
        db,
        repo_id=repo_id,
        source="manifest",
        keep_skill_ids=set(by_skill.keys()),
    )


def _language_to_repo_skills(
    languages: dict,
    db: Session,
    repo_id: int,
):
    total_bytes = sum(int(v) for v in languages.values() if v) or 1

    by_skill: dict[int, tuple[str, int]] = {}
    for lang_name, bytes_count in languages.items():
        skill = resolve_alias(db, lang_name)
        if not skill:
            continue
        prev = by_skill.get(skill.id)
        if prev is None or int(bytes_count) > prev[1]:
            by_skill[skill.id] = (lang_name, int(bytes_count))

    for skill_id, (lang_name, bytes_count) in by_skill.items():
        share = Decimal(bytes_count) / Decimal(total_bytes)
        weight = min(Decimal("0.950"), Decimal("0.500") + share)

        row = db.scalar(
            select(RepoSkill).where(
                RepoSkill.repo_id == repo_id,
                RepoSkill.skill_id == skill_id,
                RepoSkill.source == "language",
            )
        )
        if row is None:
            row = RepoSkill(
                repo_id=repo_id,
                skill_id=skill_id,
                source="language",
            )
            db.add(row)

        row.weight = weight.quantize(Decimal("0.001"))
        row.detail = {
            "language": lang_name,
            "bytes": bytes_count,
            "share": float(share),
        }

    _prune_repo_skills(
        db,
        repo_id=repo_id,
        source="language",
        keep_skill_ids=set(by_skill.keys()),
    )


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


def sync_repos(
    user_id: int,
    db: Session,
    *,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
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
        total = len(remote_repos)
        if on_progress is not None:
            on_progress(0, total)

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

            manifests = collect_repo_manifests(
                token, repo_name, fetch_file=fetch_repo_file
            )
            existing.manifests = manifests or None

            if not existing.is_fork:
                _manifests_to_repo_skills(
                    manifests=manifests or {}, db=db, repo_id=existing.id
                )

                languages = existing.languages or {}
                _language_to_repo_skills(
                    languages=languages, db=db, repo_id=existing.id
                )
                _topics_to_repo_skills(
                    topics=existing.topics, db=db, repo_id=existing.id
                )
                _description_to_repo_skills(
                    description=existing.description,
                    db=db,
                    repo_id=existing.id,
                )
            else:
                db.execute(delete(RepoSkill).where(RepoSkill.repo_id == existing.id))

            synced_repos += 1
            if on_progress is not None:
                on_progress(synced_repos, total)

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
