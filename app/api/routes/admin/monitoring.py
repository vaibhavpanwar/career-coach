from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.admin_deps import get_current_admin
from app.database.session import get_db
from app.models.llm_call import LLMCallStatus
from app.schemas.admin import (
    AdminActivityResponse,
    AdminLlmCallsResponse,
    AdminLlmSummaryResponse,
    AdminMentorConversationsResponse,
    AdminMentorMessagesResponse,
    AdminOverviewResponse,
    AdminResponse,
    AdminUserCareerMemoryResponse,
    AdminUserDetailResponse,
    AdminUserGithubResponse,
    AdminUserJobsResponse,
    AdminUserResumeIntelligenceResponse,
    AdminUsersResponse,
)
from app.services import admin_analytics as analytics

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
def overview(
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    return analytics.get_overview(db)


@router.get("/users")
def list_users(
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=255),
) -> AdminUsersResponse:
    return analytics.list_users(db, page=page, page_size=page_size, q=q)


@router.get("/users/{user_id}")
def get_user(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserDetailResponse:
    return analytics.get_user_detail(db, user_id)


@router.get("/users/{user_id}/mentor/conversations")
def get_user_mentor_conversations(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> AdminMentorConversationsResponse:
    return analytics.get_user_mentor_conversations(
        db, user_id, page=page, page_size=page_size
    )


@router.get("/users/{user_id}/mentor/conversations/{conversation_id}/messages")
def get_user_mentor_messages(
    user_id: int,
    conversation_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> AdminMentorMessagesResponse:
    return analytics.get_user_mentor_messages(
        db,
        user_id,
        conversation_id,
        page=page,
        page_size=page_size,
    )


@router.get("/users/{user_id}/github")
def get_user_github(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserGithubResponse:
    return analytics.get_user_github(db, user_id)


@router.get("/users/{user_id}/career-memory")
def get_user_career_memory(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserCareerMemoryResponse:
    return analytics.get_user_career_memory(db, user_id)


@router.get("/users/{user_id}/resume/intelligence")
def get_user_resume_intelligence(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserResumeIntelligenceResponse:
    return analytics.get_user_resume_intelligence(db, user_id)


@router.get("/users/{user_id}/jobs")
def get_user_jobs(
    user_id: int,
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    evaluated_only: bool = Query(True),
) -> AdminUserJobsResponse:
    return analytics.get_user_jobs(
        db,
        user_id,
        page=page,
        page_size=page_size,
        evaluated_only=evaluated_only,
    )


@router.get("/llm/summary")
def llm_summary(
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
) -> AdminLlmSummaryResponse:
    return analytics.get_llm_summary(db, from_date=from_date, to_date=to_date)


@router.get("/llm/calls")
def llm_calls(
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int | None = Query(None),
    feature: str | None = Query(None, max_length=50),
    status: LLMCallStatus | None = Query(None),
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
) -> AdminLlmCallsResponse:
    return analytics.list_llm_calls(
        db,
        page=page,
        page_size=page_size,
        user_id=user_id,
        feature=feature,
        status=status,
        from_date=from_date,
        to_date=to_date,
    )


@router.get("/activity/recent")
def recent_activity(
    _: AdminResponse = Depends(get_current_admin),
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=50),
) -> AdminActivityResponse:
    return analytics.get_recent_activity(db, limit=limit)
