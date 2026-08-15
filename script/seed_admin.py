"""Create or update the admin account (manual seed only — no HTTP endpoint).

Usage:
  # Interactive (recommended for special characters in password):
  ADMIN_EMAIL=you@example.com PYTHONPATH=. uv run python script/seed_admin.py

  # Env vars (use single quotes if password has shell metacharacters):
  ADMIN_EMAIL=you@example.com ADMIN_PASSWORD='p@ss?><' PYTHONPATH=. uv run python script/seed_admin.py

  # From file (password is first line, no trailing newline required):
  ADMIN_EMAIL=you@example.com ADMIN_PASSWORD_FILE=/path/to/secret.txt PYTHONPATH=. uv run python script/seed_admin.py
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auth.password import hash_password  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.admin_user import AdminUser  # noqa: E402


def _read_password(args: argparse.Namespace) -> str:
    if args.password_file:
        return Path(args.password_file).read_text(encoding="utf-8").strip("\n\r")
    if args.password:
        return args.password
    env_password = os.environ.get("ADMIN_PASSWORD", "")
    if env_password:
        return env_password
    if sys.stdin.isatty():
        return getpass.getpass("Admin password: ")
    return sys.stdin.read().strip("\n\r")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or update the admin user.")
    parser.add_argument(
        "--email",
        default=os.environ.get("ADMIN_EMAIL", "").strip(),
        help="Admin email (or set ADMIN_EMAIL)",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Admin password (or set ADMIN_PASSWORD; avoid shell escaping with --password-file or prompt)",
    )
    parser.add_argument(
        "--password-file",
        default=os.environ.get("ADMIN_PASSWORD_FILE", "").strip() or None,
        help="Read password from file (or set ADMIN_PASSWORD_FILE)",
    )
    args = parser.parse_args()

    email = args.email.strip()
    password = _read_password(args)

    if not email:
        print("Set ADMIN_EMAIL or pass --email.", file=sys.stderr)
        sys.exit(1)
    if not password:
        print(
            "Set ADMIN_PASSWORD, pass --password, use --password-file, or enter at prompt.",
            file=sys.stderr,
        )
        sys.exit(1)
    if len(password) < 5:
        print("Password must be at least 5 characters.", file=sys.stderr)
        sys.exit(1)

    with SessionLocal() as db:
        admin = db.scalar(select(AdminUser).where(AdminUser.email == email))
        if admin is None:
            admin = AdminUser(email=email, hashed_password=hash_password(password))
            db.add(admin)
            action = "created"
        else:
            admin.hashed_password = hash_password(password)
            action = "updated"

        db.commit()
        db.refresh(admin)

    print(f"Admin user {action}: id={admin.id} email={admin.email}")


if __name__ == "__main__":
    main()
