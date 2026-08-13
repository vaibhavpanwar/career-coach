from datetime import datetime, timezone
from urllib.parse import urlencode

import jwt
from fastapi import HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import create_access_token, decode_access_token
from app.core.config import settings
from app.helpers.crypto import encrypt_token
from app.helpers.github_oauth import (
    build_authorize_url,
    exchange_code_for_token,
    fetch_github_user,
)
from app.models import GithubConnection
from app.schemas.github_oauth import GithubStatusResponse


def get_connect_url(user_id: int) -> str:
    state = create_access_token(str(user_id))
    return build_authorize_url(state)


def get_connection_status(user_id: int, db: Session) -> GithubStatusResponse:
    connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if not connection or connection.revoked_at is not None:
        return GithubStatusResponse(connected=False)

    return GithubStatusResponse(
        connected=True,
        username=connection.github_username,
        avatar=connection.github_avatar,
        github_user_id=connection.github_user_id,
        connected_at=connection.connected_at,
        last_synced_at=connection.last_synced_at,
        revoked_at=connection.revoked_at,
    )


def _frontend_redirect(**params: str) -> RedirectResponse:
    origin = settings.frontend_origin.rstrip("/")
    query = urlencode({k: v for k, v in params.items() if v is not None})
    url = f"{origin}/onboarding"
    if query:
        url = f"{url}?{query}"
    return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)


def handle_callback(code: str, state: str, db: Session) -> RedirectResponse:
    try:
        payload = decode_access_token(state)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return _frontend_redirect(github="error", reason="invalid_state")

    try:
        access_token, token_scope = exchange_code_for_token(code)
        now = datetime.now(timezone.utc)

        gh_user = fetch_github_user(access_token)
        github_user_id = str(gh_user["id"])
        github_username = gh_user["login"]
        github_avatar = gh_user.get("avatar_url")

        connection = db.scalar(
            select(GithubConnection).where(GithubConnection.user_id == user_id)
        )
        if connection:
            connection.github_user_id = github_user_id
            connection.github_username = github_username
            connection.github_avatar = github_avatar
            connection.access_token_encrypted = encrypt_token(access_token)
            connection.token_scope = token_scope
            connection.connected_at = now
            connection.revoked_at = None
        else:
            connection = GithubConnection(
                user_id=user_id,
                github_user_id=github_user_id,
                github_username=github_username,
                github_avatar=github_avatar,
                access_token_encrypted=encrypt_token(access_token),
                token_scope=token_scope,
                connected_at=now,
                revoked_at=None,
            )
            db.add(connection)

        db.commit()
        db.refresh(connection)

        return _frontend_redirect(
            github="connected",
            username=connection.github_username or "",
        )
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else "oauth_failed"
        return _frontend_redirect(github="error", reason=detail[:120])
    except Exception:
        return _frontend_redirect(github="error", reason="oauth_failed")
