"""Seed demo accounts for product demos (Shekhar Bhowmick + Swarnajit Kadam).

Usage:
  PYTHONPATH=. uv run python script/seed_demo.py
  PYTHONPATH=. uv run python script/seed_demo.py --reset
  PYTHONPATH=. uv run python script/seed_demo.py --dry-run
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import yaml
from sqlalchemy import delete, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auth.password import hash_password, verify_password  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.helpers.cloudinary_upload import upload_resume_pdf_bytes  # noqa: E402
from app.helpers.crypto import encrypt_token  # noqa: E402
from app.models import (  # noqa: E402
    GithubCommit,
    GithubConnection,
    GithubRepo,
    Profile,
    Resume,
    User,
)
from app.models.skill import Skill  # noqa: E402
from app.models.user_skill import RepoSkill  # noqa: E402
from script.seed_skills import seed as seed_skills  # noqa: E402

ACCOUNTS_PATH = ROOT / "data" / "demo" / "accounts.yaml"
RESUMES_DIR = ROOT / "data" / "demo" / "resumes"
DEFAULT_PASSWORD = os.environ.get("DEMO_SEED_PASSWORD", "Demo@2026")
DEMO_TOKEN = "demo-seed-no-sync"


def _minimal_pdf_bytes(text: str) -> bytes:
    """Build a tiny valid PDF from plain text (ASCII-safe lines)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()][:40]
    parts = ["BT", "/F1 10 Tf"]
    for i, line in enumerate(lines):
        safe = (
            line[:95]
            .encode("ascii", errors="replace")
            .decode("ascii")
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )
        if i == 0:
            parts.append("50 750 Td")
        else:
            parts.append("T*")
        parts.append(f"({safe}) Tj")
    parts.append("ET")
    stream = "\n".join(parts) + "\n"
    stream_len = len(stream.encode("latin-1"))

    body = (
        f"%PDF-1.4\n"
        f"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        f"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        f"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        f"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        f"4 0 obj<</Length {stream_len}>>stream\n"
        f"{stream}endstream\n"
        f"endobj\n"
        f"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        f"xref\n0 6\n0000000000 65535 f \n"
        f"trailer<</Size 6/Root 1 0 R>>\n"
        f"startxref\n0\n%%EOF\n"
    )
    return body.encode("latin-1")


def load_accounts() -> list[dict]:
    data = yaml.safe_load(ACCOUNTS_PATH.read_text(encoding="utf-8"))
    accounts = data.get("accounts") or []
    if len(accounts) < 1:
        raise SystemExit(f"No accounts found in {ACCOUNTS_PATH}")
    return accounts


def demo_emails(accounts: list[dict]) -> list[str]:
    return [a["user"]["email"] for a in accounts]


def reset_demo_users(db, emails: list[str]) -> int:
    users = db.scalars(select(User).where(User.email.in_(emails))).all()
    ids = [u.id for u in users]
    if not ids:
        return 0
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()
    return len(ids)


def get_skill_by_slug(db, slug: str) -> Skill | None:
    return db.scalar(select(Skill).where(Skill.slug == slug.strip().lower()))


def upsert_user(db, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, hashed_password=hash_password(password))
        db.add(user)
        db.flush()
    else:
        user.hashed_password = hash_password(password)
    return user


def upsert_profile(db, user_id: int, payload: dict) -> Profile:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile is None:
        profile = Profile(user_id=user_id)
        db.add(profile)
    for field, value in payload.items():
        setattr(profile, field, value)
    return profile


def upsert_resume(
    db,
    user_id: int,
    *,
    text: str,
    pdf_filename: str,
    intelligence: dict,
    dry_run: bool,
) -> None:
    if dry_run:
        return

    pdf_bytes = _minimal_pdf_bytes(text)
    uploaded = upload_resume_pdf_bytes(pdf_bytes, pdf_filename)

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if resume is None:
        resume = Resume(user_id=user_id)
        db.add(resume)

    resume.original_filename = pdf_filename
    resume.storage_path = uploaded["storage_path"]
    resume.content_type = uploaded["content_type"]
    resume.file_size = uploaded["file_size"]
    resume.extracted_text = text
    resume.intelligence = intelligence


def upsert_github_connection(
    db,
    user_id: int,
    github: dict,
    *,
    dry_run: bool,
) -> GithubConnection | None:
    if dry_run:
        return None

    now = datetime.now(timezone.utc)
    connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if connection is None:
        connection = GithubConnection(user_id=user_id)
        db.add(connection)

    connection.github_user_id = str(github["github_user_id"])
    connection.github_username = github["username"]
    connection.github_avatar = github.get("avatar")
    connection.access_token_encrypted = encrypt_token(DEMO_TOKEN)
    connection.token_scope = "repo"
    connection.connected_at = now - timedelta(days=14)
    connection.last_synced_at = now - timedelta(hours=2)
    connection.revoked_at = None
    return connection


def upsert_github_repos(
    db,
    user_id: int,
    github_username: str,
    repos: list[dict],
    *,
    dry_run: bool,
) -> None:
    if dry_run:
        return

    now = datetime.now(timezone.utc)
    for repo_data in repos:
        github_repo_id = int(repo_data["github_repo_id"])
        repo = db.scalar(
            select(GithubRepo).where(
                GithubRepo.user_id == user_id,
                GithubRepo.github_repo_id == github_repo_id,
            )
        )
        if repo is None:
            repo = GithubRepo(
                user_id=user_id,
                github_repo_id=github_repo_id,
                name=repo_data["name"],
                full_name=repo_data["full_name"],
                html_url=f"https://github.com/{repo_data['full_name']}",
            )
            db.add(repo)
        else:
            repo.name = repo_data["name"]
            repo.full_name = repo_data["full_name"]
            repo.html_url = f"https://github.com/{repo_data['full_name']}"

        repo.description = repo_data.get("description")
        repo.language = repo_data.get("language")
        repo.stars = int(repo_data.get("stars") or 0)
        repo.forks = int(repo_data.get("forks") or 0)
        repo.is_private = False
        repo.is_fork = False
        repo.pushed_at = now - timedelta(days=3)
        repo.languages = repo_data.get("languages")
        repo.topics = repo_data.get("topics")
        repo.readme_text = repo_data.get("readme_text")
        repo.default_branch = "main"
        repo.size_kb = 420
        repo.skills_extracted_at = now - timedelta(hours=2)
        db.flush()  # need repo.id before repo_skills / commits

        # Replace repo_skills for this repo
        db.execute(delete(RepoSkill).where(RepoSkill.repo_id == repo.id))
        for skill_row in repo_data.get("repo_skills") or []:
            skill = get_skill_by_slug(db, skill_row["slug"])
            if skill is None:
                print(
                    f"  warn: skill slug not found: {skill_row['slug']} "
                    f"(run seed_skills first)"
                )
                continue
            db.add(
                RepoSkill(
                    repo_id=repo.id,
                    skill_id=skill.id,
                    source=skill_row["source"],
                    weight=Decimal(str(skill_row.get("weight", "0.800"))),
                    detail={"seed": True},
                )
            )

        # Replace commits for this repo
        db.execute(delete(GithubCommit).where(GithubCommit.repo_id == repo.id))
        for i, commit_data in enumerate(repo_data.get("commits") or []):
            committed_at = now - timedelta(days=7 + i)
            db.add(
                GithubCommit(
                    repo_id=repo.id,
                    sha=commit_data["sha"],
                    message=commit_data["message"],
                    author_name=github_username,
                    author_email=f"{github_username}@users.noreply.github.com",
                    html_url=(
                        f"https://github.com/{repo_data['full_name']}/commit/"
                        f"{commit_data['sha']}"
                    ),
                    committed_at=committed_at,
                )
            )


def seed_account(db, account: dict, *, password: str, dry_run: bool) -> None:
    email = account["user"]["email"]
    name = account["profile"]["full_name"]
    print(f"\n→ {name} ({email})")

    if dry_run:
        print("  dry-run: would upsert user, profile, resume, github")
        return

    user = upsert_user(db, email, password)
    upsert_profile(db, user.id, account["profile"])

    resume_cfg = account["resume"]
    text_path = RESUMES_DIR / resume_cfg["text_file"]
    if not text_path.exists():
        raise FileNotFoundError(f"Resume text not found: {text_path}")
    resume_text = text_path.read_text(encoding="utf-8")

    upsert_resume(
        db,
        user.id,
        text=resume_text,
        pdf_filename=resume_cfg["pdf_filename"],
        intelligence=resume_cfg["intelligence"],
        dry_run=dry_run,
    )

    github = account["github"]
    upsert_github_connection(db, user.id, github, dry_run=dry_run)
    upsert_github_repos(
        db,
        user.id,
        github["username"],
        github.get("repos") or [],
        dry_run=dry_run,
    )

    db.commit()
    print("  done")


def verify_seed(db, accounts: list[dict], password: str) -> None:
    """Post-seed sanity checks — raises if anything is missing."""
    errors: list[str] = []

    for account in accounts:
        email = account["user"]["email"]
        expected_name = account["profile"]["full_name"]
        expected_repos = len(account["github"].get("repos") or [])
        expected_repo_skills = sum(
            len(r.get("repo_skills") or []) for r in account["github"].get("repos") or []
        )
        expected_commits = sum(
            len(r.get("commits") or []) for r in account["github"].get("repos") or []
        )

        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            errors.append(f"{email}: user not found")
            continue
        if not verify_password(plain=password, hashed=user.hashed_password):
            errors.append(f"{email}: password mismatch")

        profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
        if profile is None or profile.full_name != expected_name:
            errors.append(f"{email}: profile missing or wrong name")

        resume = db.scalar(select(Resume).where(Resume.user_id == user.id))
        if resume is None:
            errors.append(f"{email}: resume missing")
        elif not resume.storage_path or not resume.extracted_text:
            errors.append(f"{email}: resume storage_path or extracted_text empty")
        elif not resume.intelligence or not resume.intelligence.get("skills"):
            errors.append(f"{email}: resume intelligence missing skills")

        conn = db.scalar(
            select(GithubConnection).where(GithubConnection.user_id == user.id)
        )
        if conn is None or conn.revoked_at is not None:
            errors.append(f"{email}: github connection missing or revoked")
        elif conn.github_username != account["github"]["username"]:
            errors.append(f"{email}: github username mismatch")

        repos = db.scalars(
            select(GithubRepo).where(GithubRepo.user_id == user.id)
        ).all()
        if len(repos) != expected_repos:
            errors.append(
                f"{email}: expected {expected_repos} repos, got {len(repos)}"
            )
        for repo in repos:
            if not repo.name or not repo.full_name or not repo.html_url:
                errors.append(f"{email}: repo {repo.id} has null required fields")

        repo_ids = [r.id for r in repos]
        repo_skill_count = 0
        commit_count = 0
        if repo_ids:
            repo_skill_count = len(
                db.scalars(
                    select(RepoSkill).where(RepoSkill.repo_id.in_(repo_ids))
                ).all()
            )
            commit_count = len(
                db.scalars(
                    select(GithubCommit).where(GithubCommit.repo_id.in_(repo_ids))
                ).all()
            )
        if repo_skill_count < expected_repo_skills:
            errors.append(
                f"{email}: expected >={expected_repo_skills} repo_skills, "
                f"got {repo_skill_count}"
            )
        if commit_count < expected_commits:
            errors.append(
                f"{email}: expected >={expected_commits} commits, got {commit_count}"
            )

        print(
            f"  ✓ {expected_name}: profile, resume, github ({len(repos)} repos, "
            f"{repo_skill_count} repo_skills, {commit_count} commits)"
        )

    if errors:
        raise SystemExit("Seed verification failed:\n  - " + "\n  - ".join(errors))


def print_cheatsheet(accounts: list[dict], password: str) -> None:
    print("\n" + "=" * 60)
    print("Demo login cheatsheet")
    print("=" * 60)
    print(f"Password (both accounts): {password}")
    print()
    for account in accounts:
        profile = account["profile"]
        github = account["github"]
        print(f"  {profile['full_name']}")
        print(f"    email:    {account['user']['email']}")
        print(f"    github:   @{github['username']} (mock — do not sync)")
        print(f"    persona:  {profile['current_role']} · {profile['preferred_locations'][0]}")
    print()
    print("After login:")
    print("  1. Proof profile → POST /proof-profile/rebuild (live demo)")
    print("  2. Jobs → search manually via JSearch")
    print("  3. Mentor → create chats yourself")
    print("  Do NOT click GitHub Sync — token is a demo placeholder.")
    print("=" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo accounts")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing demo users before seeding",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate YAML and print plan without writing",
    )
    parser.add_argument(
        "--skip-skills",
        action="store_true",
        help="Skip skills catalog seed (if already done)",
    )
    args = parser.parse_args()

    accounts = load_accounts()
    emails = demo_emails(accounts)

    print("Demo seed starting…")
    print(f"  accounts file: {ACCOUNTS_PATH}")
    print(f"  password env:  DEMO_SEED_PASSWORD (default: {DEFAULT_PASSWORD})")

    if not args.skip_skills and not args.dry_run:
        print("\nSeeding skills catalog…")
        seed_skills()

    with SessionLocal() as db:
        if args.reset and not args.dry_run:
            removed = reset_demo_users(db, emails)
            print(f"\nReset: removed {removed} demo user(s)")

        for account in accounts:
            seed_account(db, account, password=DEFAULT_PASSWORD, dry_run=args.dry_run)

        if not args.dry_run:
            print("\nVerifying seed…")
            verify_seed(db, accounts, DEFAULT_PASSWORD)

    print_cheatsheet(accounts, DEFAULT_PASSWORD)


if __name__ == "__main__":
    main()
