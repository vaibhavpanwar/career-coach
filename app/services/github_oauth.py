from datetime import datetime, timezone
import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import create_access_token, decode_access_token
from app.helpers.crypto import encrypt_token
from app.helpers.github_oauth import (
    build_authorize_url,
    exchange_code_for_token,
    fetch_github_user,
)
from app.models import GithubConnection


def get_connect_url(user_id: int) -> str:
    state = create_access_token(str(user_id))
    return build_authorize_url(state)


def handle_callback(code: str, state: str, db: Session) -> dict:
    try:
        payload = decode_access_token(state)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state",
        )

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

    return {
        "ok": True,
        "username": connection.github_username,
        "avatar": connection.github_avatar,
    }
