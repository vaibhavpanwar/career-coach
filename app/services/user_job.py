from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.schemas.auth import AuthRequest, TokenResponse
from app.schemas.user_job import JSearchJobResponse


def fetch_user_jobs(data: AuthRequest, db: Session) -> JSearchJobResponse:
    return []
