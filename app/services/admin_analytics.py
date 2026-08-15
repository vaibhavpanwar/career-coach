from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    BackgroundJob,
    CareerMemory,
    GithubCommit,
    GithubConnection,
    GithubRepo,
    LLMCall,
    MentorConversation,
    MentorMessage,
    Profile,
    Resume,
    User,
    UserJob,
)
from app.models.background_job import BGJobStatus
from app.models.llm_call import LLMCallStatus
from app.schemas.admin import (
    AdminActivityItem,
    AdminActivityResponse,
    AdminBackgroundJobSummary,
    AdminEvaluatedJobRow,
    AdminGithubConnectionSummary,
    AdminGithubRepoRow,
    AdminLlmCallRow,
    AdminLlmCallsResponse,
    AdminLlmDailyPoint,
    AdminLlmFeatureBreakdown,
    AdminLlmFeatureSummary,
    AdminLlmModelBreakdown,
    AdminLlmSummaryResponse,
    AdminMentorConversationRow,
    AdminMentorConversationsResponse,
    AdminMentorMessageRow,
    AdminMentorMessagesResponse,
    AdminMentorSummary,
    AdminOverviewResponse,
    AdminProfileSummary,
    AdminRecentLlmCall,
    AdminResumeSummary,
    AdminTopSpender,
    AdminUserCareerMemoryResponse,
    AdminUserDetailResponse,
    AdminUserGithubResponse,
    AdminUserJobsResponse,
    AdminUserResumeIntelligenceResponse,
    AdminUserSummary,
    AdminUsersResponse,
)


def _utc_today_start() -> datetime:
    now = datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _utc_week_start() -> datetime:
    return _utc_today_start() - timedelta(days=7)


def _decimal(value: Decimal | None) -> Decimal:
    return value if value is not None else Decimal("0")


def _require_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def get_overview(db: Session) -> AdminOverviewResponse:
    today_start = _utc_today_start()
    week_start = _utc_week_start()

    users_total = db.scalar(select(func.count()).select_from(User)) or 0
    users_today = (
        db.scalar(
            select(func.count()).select_from(User).where(User.created_at >= today_start)
        )
        or 0
    )
    users_last_7_days = (
        db.scalar(
            select(func.count()).select_from(User).where(User.created_at >= week_start)
        )
        or 0
    )

    resumes_uploaded = db.scalar(select(func.count()).select_from(Resume)) or 0
    resumes_analyzed = (
        db.scalar(
            select(func.count())
            .select_from(Resume)
            .where(Resume.intelligence.isnot(None))
        )
        or 0
    )

    mentor_conversations = (
        db.scalar(select(func.count()).select_from(MentorConversation)) or 0
    )
    mentor_messages = db.scalar(select(func.count()).select_from(MentorMessage)) or 0

    llm_calls_total = db.scalar(select(func.count()).select_from(LLMCall)) or 0
    llm_spend_today_usd = _decimal(
        db.scalar(
            select(func.coalesce(func.sum(LLMCall.cost_usd), 0)).where(
                LLMCall.created_at >= today_start
            )
        )
    )
    llm_spend_all_time_usd = _decimal(
        db.scalar(select(func.coalesce(func.sum(LLMCall.cost_usd), 0)))
    )
    llm_errors = (
        db.scalar(
            select(func.count())
            .select_from(LLMCall)
            .where(LLMCall.status == LLMCallStatus.ERROR)
        )
        or 0
    )

    user_jobs_saved = db.scalar(select(func.count()).select_from(UserJob)) or 0

    bg_rows = db.execute(
        select(BackgroundJob.status, func.count()).group_by(BackgroundJob.status)
    ).all()
    background_jobs = {job_status.value: count for job_status, count in bg_rows}
    for job_status in BGJobStatus:
        background_jobs.setdefault(job_status.value, 0)

    github_connected_users = (
        db.scalar(select(func.count()).select_from(GithubConnection)) or 0
    )

    return AdminOverviewResponse(
        users_total=users_total,
        users_today=users_today,
        users_last_7_days=users_last_7_days,
        resumes_uploaded=resumes_uploaded,
        resumes_analyzed=resumes_analyzed,
        mentor_conversations=mentor_conversations,
        mentor_messages=mentor_messages,
        llm_calls_total=llm_calls_total,
        llm_spend_today_usd=llm_spend_today_usd,
        llm_spend_all_time_usd=llm_spend_all_time_usd,
        llm_errors=llm_errors,
        user_jobs_saved=user_jobs_saved,
        background_jobs=background_jobs,
        github_connected_users=github_connected_users,
    )


def _user_activity_subqueries():
    mentor_conv = (
        select(
            MentorConversation.user_id.label("user_id"),
            func.count().label("mentor_conversations"),
        )
        .group_by(MentorConversation.user_id)
        .subquery()
    )
    mentor_msg = (
        select(
            MentorConversation.user_id.label("user_id"),
            func.count(MentorMessage.id).label("mentor_messages"),
        )
        .join(MentorMessage, MentorMessage.conversation_id == MentorConversation.id)
        .group_by(MentorConversation.user_id)
        .subquery()
    )
    saved_jobs = (
        select(
            UserJob.user_id.label("user_id"),
            func.count().label("saved_jobs"),
        )
        .group_by(UserJob.user_id)
        .subquery()
    )
    llm_stats = (
        select(
            LLMCall.user_id.label("user_id"),
            func.count().label("llm_calls"),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("llm_spend_usd"),
            func.max(LLMCall.created_at).label("last_llm_at"),
        )
        .where(LLMCall.user_id.isnot(None))
        .group_by(LLMCall.user_id)
        .subquery()
    )
    last_mentor_msg = (
        select(
            MentorConversation.user_id.label("user_id"),
            func.max(MentorMessage.created_at).label("last_mentor_at"),
        )
        .join(MentorMessage, MentorMessage.conversation_id == MentorConversation.id)
        .group_by(MentorConversation.user_id)
        .subquery()
    )
    resume_activity = select(
        Resume.user_id.label("user_id"),
        Resume.created_at.label("resume_created_at"),
        Resume.intelligence.isnot(None).label("resume_analyzed"),
    ).subquery()
    return (
        mentor_conv,
        mentor_msg,
        saved_jobs,
        llm_stats,
        last_mentor_msg,
        resume_activity,
    )


def list_users(
    db: Session,
    *,
    page: int,
    page_size: int,
    q: str | None,
) -> AdminUsersResponse:
    (
        mentor_conv,
        mentor_msg,
        saved_jobs,
        llm_stats,
        last_mentor_msg,
        resume_activity,
    ) = _user_activity_subqueries()

    if q:
        email_filter = User.email.ilike(f"%{q}%")
    else:
        email_filter = None

    count_stmt = select(func.count()).select_from(User)
    if email_filter is not None:
        count_stmt = count_stmt.where(email_filter)
    total = db.scalar(count_stmt) or 0

    stmt = (
        select(
            User.id,
            User.email,
            User.created_at,
            Profile.id.isnot(None).label("has_profile"),
            resume_activity.c.user_id.isnot(None).label("has_resume"),
            func.coalesce(resume_activity.c.resume_analyzed, False).label(
                "resume_analyzed"
            ),
            func.coalesce(mentor_conv.c.mentor_conversations, 0).label(
                "mentor_conversations"
            ),
            func.coalesce(mentor_msg.c.mentor_messages, 0).label("mentor_messages"),
            func.coalesce(saved_jobs.c.saved_jobs, 0).label("saved_jobs"),
            func.coalesce(llm_stats.c.llm_calls, 0).label("llm_calls"),
            func.coalesce(llm_stats.c.llm_spend_usd, 0).label("llm_spend_usd"),
            func.greatest(
                User.created_at,
                func.coalesce(resume_activity.c.resume_created_at, User.created_at),
                func.coalesce(last_mentor_msg.c.last_mentor_at, User.created_at),
                func.coalesce(llm_stats.c.last_llm_at, User.created_at),
            ).label("last_activity_at"),
        )
        .outerjoin(Profile, Profile.user_id == User.id)
        .outerjoin(resume_activity, resume_activity.c.user_id == User.id)
        .outerjoin(mentor_conv, mentor_conv.c.user_id == User.id)
        .outerjoin(mentor_msg, mentor_msg.c.user_id == User.id)
        .outerjoin(saved_jobs, saved_jobs.c.user_id == User.id)
        .outerjoin(llm_stats, llm_stats.c.user_id == User.id)
        .outerjoin(last_mentor_msg, last_mentor_msg.c.user_id == User.id)
    )
    if email_filter is not None:
        stmt = stmt.where(email_filter)

    rows = db.execute(
        stmt.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        AdminUserSummary(
            id=row.id,
            email=row.email,
            created_at=row.created_at,
            has_profile=row.has_profile,
            has_resume=row.has_resume,
            resume_analyzed=row.resume_analyzed,
            mentor_conversations=row.mentor_conversations,
            mentor_messages=row.mentor_messages,
            saved_jobs=row.saved_jobs,
            llm_calls=row.llm_calls,
            llm_spend_usd=_decimal(row.llm_spend_usd),
            last_activity_at=row.last_activity_at,
        )
        for row in rows
    ]

    return AdminUsersResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_user_detail(db: Session, user_id: int) -> AdminUserDetailResponse:
    user = _require_user(db, user_id)

    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    profile_summary = None
    if profile:
        profile_summary = AdminProfileSummary(
            full_name=profile.full_name,
            current_role=profile.current_role,
            experience_years=profile.experience_years,
        )

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    resume_summary = None
    if resume:
        resume_summary = AdminResumeSummary(
            original_filename=resume.original_filename,
            analyzed=resume.intelligence is not None,
            created_at=resume.created_at,
        )

    mentor_conversations = (
        db.scalar(
            select(func.count())
            .select_from(MentorConversation)
            .where(MentorConversation.user_id == user_id)
        )
        or 0
    )
    mentor_messages = (
        db.scalar(
            select(func.count())
            .select_from(MentorMessage)
            .join(
                MentorConversation,
                MentorConversation.id == MentorMessage.conversation_id,
            )
            .where(MentorConversation.user_id == user_id)
        )
        or 0
    )
    mentor_cost = _decimal(
        db.scalar(
            select(func.coalesce(func.sum(MentorConversation.total_cost_usd), 0)).where(
                MentorConversation.user_id == user_id
            )
        )
    )

    llm_feature_rows = db.execute(
        select(
            LLMCall.feature,
            func.count().label("calls"),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("spend_usd"),
        )
        .where(LLMCall.user_id == user_id)
        .group_by(LLMCall.feature)
        .order_by(func.sum(LLMCall.cost_usd).desc())
    ).all()
    llm_by_feature = [
        AdminLlmFeatureSummary(
            feature=row.feature,
            calls=row.calls,
            spend_usd=_decimal(row.spend_usd),
        )
        for row in llm_feature_rows
    ]

    recent_rows = db.execute(
        select(LLMCall)
        .where(LLMCall.user_id == user_id)
        .order_by(LLMCall.created_at.desc())
        .limit(10)
    ).scalars()
    recent_llm_calls = [
        AdminRecentLlmCall(
            id=call.id,
            feature=call.feature,
            model=call.model,
            cost_usd=call.cost_usd,
            status=call.status.value,
            created_at=call.created_at,
        )
        for call in recent_rows
    ]

    bg_rows = db.execute(
        select(BackgroundJob.status, func.count())
        .where(BackgroundJob.user_id == user_id)
        .group_by(BackgroundJob.status)
    ).all()
    by_status = {job_status.value: count for job_status, count in bg_rows}
    for job_status in BGJobStatus:
        by_status.setdefault(job_status.value, 0)
    bg_total = sum(by_status.values())

    return AdminUserDetailResponse(
        id=user.id,
        email=user.email,
        created_at=user.created_at,
        profile=profile_summary,
        resume=resume_summary,
        mentor=AdminMentorSummary(
            conversations=mentor_conversations,
            messages=mentor_messages,
            total_cost_usd=mentor_cost,
        ),
        llm_by_feature=llm_by_feature,
        recent_llm_calls=recent_llm_calls,
        background_jobs=AdminBackgroundJobSummary(total=bg_total, by_status=by_status),
    )


def _resolve_date_range(
    from_date: date | None,
    to_date: date | None,
) -> tuple[datetime, datetime, date, date]:
    today = datetime.now(UTC).date()
    resolved_to = to_date or today
    resolved_from = from_date or (resolved_to - timedelta(days=30))
    start = datetime.combine(resolved_from, datetime.min.time(), tzinfo=UTC)
    end = datetime.combine(
        resolved_to + timedelta(days=1), datetime.min.time(), tzinfo=UTC
    )
    return start, end, resolved_from, resolved_to


def get_llm_summary(
    db: Session,
    *,
    from_date: date | None,
    to_date: date | None,
) -> AdminLlmSummaryResponse:
    start, end, resolved_from, resolved_to = _resolve_date_range(from_date, to_date)
    date_filter = (LLMCall.created_at >= start) & (LLMCall.created_at < end)

    total_calls = (
        db.scalar(select(func.count()).select_from(LLMCall).where(date_filter)) or 0
    )
    prompt_tokens = (
        db.scalar(
            select(func.coalesce(func.sum(LLMCall.prompt_tokens), 0)).where(date_filter)
        )
        or 0
    )
    completion_tokens = (
        db.scalar(
            select(func.coalesce(func.sum(LLMCall.completion_tokens), 0)).where(
                date_filter
            )
        )
        or 0
    )
    spend_usd = _decimal(
        db.scalar(
            select(func.coalesce(func.sum(LLMCall.cost_usd), 0)).where(date_filter)
        )
    )
    error_count = (
        db.scalar(
            select(func.count())
            .select_from(LLMCall)
            .where(date_filter, LLMCall.status == LLMCallStatus.ERROR)
        )
        or 0
    )
    error_rate = (error_count / total_calls) if total_calls else 0.0

    feature_rows = db.execute(
        select(
            LLMCall.feature,
            func.count().label("calls"),
            func.coalesce(func.sum(LLMCall.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(LLMCall.completion_tokens), 0).label(
                "completion_tokens"
            ),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("spend_usd"),
        )
        .where(date_filter)
        .group_by(LLMCall.feature)
        .order_by(func.count().desc())
    ).all()
    by_feature = [
        AdminLlmFeatureBreakdown(
            feature=row.feature,
            calls=row.calls,
            prompt_tokens=row.prompt_tokens,
            completion_tokens=row.completion_tokens,
            spend_usd=_decimal(row.spend_usd),
        )
        for row in feature_rows
    ]

    model_rows = db.execute(
        select(
            LLMCall.model,
            func.count().label("calls"),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("spend_usd"),
        )
        .where(date_filter)
        .group_by(LLMCall.model)
        .order_by(func.sum(LLMCall.cost_usd).desc())
    ).all()
    by_model = [
        AdminLlmModelBreakdown(
            model=row.model,
            calls=row.calls,
            spend_usd=_decimal(row.spend_usd),
        )
        for row in model_rows
    ]

    daily_rows = db.execute(
        select(
            cast(LLMCall.created_at, Date).label("day"),
            func.count().label("calls"),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("spend_usd"),
        )
        .where(date_filter)
        .group_by("day")
        .order_by("day")
    ).all()
    daily = [
        AdminLlmDailyPoint(
            date=row.day,
            calls=row.calls,
            spend_usd=_decimal(row.spend_usd),
        )
        for row in daily_rows
    ]

    user_alias = aliased(User)
    top_rows = db.execute(
        select(
            LLMCall.user_id,
            user_alias.email,
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("spend_usd"),
        )
        .join(user_alias, user_alias.id == LLMCall.user_id)
        .where(date_filter, LLMCall.user_id.isnot(None))
        .group_by(LLMCall.user_id, user_alias.email)
        .order_by(func.sum(LLMCall.cost_usd).desc())
        .limit(10)
    ).all()
    top_spenders = [
        AdminTopSpender(
            user_id=row.user_id,
            email=row.email,
            spend_usd=_decimal(row.spend_usd),
        )
        for row in top_rows
    ]

    uncosted_calls = (
        db.scalar(
            select(func.count())
            .select_from(LLMCall)
            .where(date_filter, LLMCall.cost_usd.is_(None))
        )
        or 0
    )

    return AdminLlmSummaryResponse(
        from_date=resolved_from,
        to_date=resolved_to,
        total_calls=total_calls,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        spend_usd=spend_usd,
        error_rate=error_rate,
        by_feature=by_feature,
        by_model=by_model,
        daily=daily,
        top_spenders=top_spenders,
        uncosted_calls=uncosted_calls,
    )


def list_llm_calls(
    db: Session,
    *,
    page: int,
    page_size: int,
    user_id: int | None,
    feature: str | None,
    status: LLMCallStatus | None,
    from_date: date | None,
    to_date: date | None,
) -> AdminLlmCallsResponse:
    stmt = select(LLMCall, User.email).outerjoin(User, User.id == LLMCall.user_id)

    if user_id is not None:
        stmt = stmt.where(LLMCall.user_id == user_id)
    if feature is not None:
        stmt = stmt.where(LLMCall.feature == feature)
    if status is not None:
        stmt = stmt.where(LLMCall.status == status)
    if from_date is not None or to_date is not None:
        start, end, _, _ = _resolve_date_range(from_date, to_date)
        stmt = stmt.where(LLMCall.created_at >= start, LLMCall.created_at < end)

    count_stmt = select(func.count()).select_from(LLMCall)
    if user_id is not None:
        count_stmt = count_stmt.where(LLMCall.user_id == user_id)
    if feature is not None:
        count_stmt = count_stmt.where(LLMCall.feature == feature)
    if status is not None:
        count_stmt = count_stmt.where(LLMCall.status == status)
    if from_date is not None or to_date is not None:
        start, end, _, _ = _resolve_date_range(from_date, to_date)
        count_stmt = count_stmt.where(
            LLMCall.created_at >= start, LLMCall.created_at < end
        )
    total = db.scalar(count_stmt) or 0

    rows = db.execute(
        stmt.order_by(LLMCall.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        AdminLlmCallRow(
            id=call.id,
            user_id=call.user_id,
            user_email=email,
            feature=call.feature,
            prompt_version=call.prompt_version,
            model=call.model,
            status=call.status.value,
            prompt_tokens=call.prompt_tokens,
            completion_tokens=call.completion_tokens,
            cost_usd=call.cost_usd,
            latency_ms=call.latency_ms,
            created_at=call.created_at,
        )
        for call, email in rows
    ]

    return AdminLlmCallsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_recent_activity(db: Session, *, limit: int) -> AdminActivityResponse:
    limit = min(max(limit, 1), 50)
    per_source = limit

    signup_rows = db.execute(
        select(User.id, User.email, User.created_at)
        .order_by(User.created_at.desc())
        .limit(per_source)
    ).all()
    resume_rows = db.execute(
        select(Resume.user_id, User.email, Resume.original_filename, Resume.created_at)
        .join(User, User.id == Resume.user_id)
        .order_by(Resume.created_at.desc())
        .limit(per_source)
    ).all()
    mentor_rows = db.execute(
        select(
            MentorConversation.user_id,
            User.email,
            MentorConversation.id,
            MentorConversation.title,
            MentorConversation.created_at,
        )
        .join(User, User.id == MentorConversation.user_id)
        .order_by(MentorConversation.created_at.desc())
        .limit(per_source)
    ).all()
    failed_job_rows = db.execute(
        select(
            BackgroundJob.user_id,
            User.email,
            BackgroundJob.id,
            BackgroundJob.kind,
            BackgroundJob.created_at,
        )
        .join(User, User.id == BackgroundJob.user_id)
        .where(BackgroundJob.status == BGJobStatus.FAILED)
        .order_by(BackgroundJob.created_at.desc())
        .limit(per_source)
    ).all()

    events: list[AdminActivityItem] = []
    for user_id, email, created_at in signup_rows:
        events.append(
            AdminActivityItem(
                type="user_signup",
                user_id=user_id,
                email=email,
                created_at=created_at,
            )
        )
    for user_id, email, filename, created_at in resume_rows:
        events.append(
            AdminActivityItem(
                type="resume_upload",
                user_id=user_id,
                email=email,
                created_at=created_at,
                metadata={"filename": filename},
            )
        )
    for user_id, email, conv_id, title, created_at in mentor_rows:
        events.append(
            AdminActivityItem(
                type="mentor_conversation",
                user_id=user_id,
                email=email,
                created_at=created_at,
                metadata={"conversation_id": conv_id, "title": title},
            )
        )
    for user_id, email, job_id, kind, created_at in failed_job_rows:
        events.append(
            AdminActivityItem(
                type="background_job_failed",
                user_id=user_id,
                email=email,
                created_at=created_at,
                metadata={"job_id": job_id, "kind": kind},
            )
        )

    events.sort(key=lambda item: item.created_at, reverse=True)
    return AdminActivityResponse(items=events[:limit])


def get_user_mentor_conversations(
    db: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
) -> AdminMentorConversationsResponse:
    _require_user(db, user_id)

    count_stmt = (
        select(func.count())
        .select_from(MentorConversation)
        .where(MentorConversation.user_id == user_id)
    )
    total = db.scalar(count_stmt) or 0

    msg_count = func.count(MentorMessage.id).label("message_count")
    rows = db.execute(
        select(MentorConversation, msg_count)
        .outerjoin(
            MentorMessage,
            MentorMessage.conversation_id == MentorConversation.id,
        )
        .where(MentorConversation.user_id == user_id)
        .group_by(MentorConversation.id)
        .order_by(MentorConversation.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        AdminMentorConversationRow(
            id=conv.id,
            title=conv.title,
            message_count=message_count,
            total_cost_usd=_decimal(conv.total_cost_usd),
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            archived_at=conv.archived_at,
        )
        for conv, message_count in rows
    ]

    return AdminMentorConversationsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_user_mentor_messages(
    db: Session,
    user_id: int,
    conversation_id: int,
    *,
    page: int,
    page_size: int,
) -> AdminMentorMessagesResponse:
    _require_user(db, user_id)

    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if conv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    count_stmt = (
        select(func.count())
        .select_from(MentorMessage)
        .where(MentorMessage.conversation_id == conversation_id)
    )
    total = db.scalar(count_stmt) or 0

    messages = db.scalars(
        select(MentorMessage)
        .where(MentorMessage.conversation_id == conversation_id)
        .order_by(MentorMessage.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        AdminMentorMessageRow(
            id=msg.id,
            role=msg.role.value,
            content=msg.content,
            tools_used=msg.tools_used,
            model=msg.model,
            tokens_in=msg.tokens_in,
            tokens_out=msg.tokens_out,
            cost_usd=msg.cost_usd,
            latency_ms=msg.latency_ms,
            finish_reason=msg.finish_reason,
            created_at=msg.created_at,
        )
        for msg in messages
    ]

    return AdminMentorMessagesResponse(
        conversation_id=conversation_id,
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_user_github(db: Session, user_id: int) -> AdminUserGithubResponse:
    _require_user(db, user_id)

    connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if connection is None:
        return AdminUserGithubResponse(connected=False, connection=None, repos=[])

    commit_count = func.count(GithubCommit.id).label("commit_count")
    repo_rows = db.execute(
        select(GithubRepo, commit_count)
        .outerjoin(GithubCommit, GithubCommit.repo_id == GithubRepo.id)
        .where(GithubRepo.user_id == user_id)
        .group_by(GithubRepo.id)
        .order_by(GithubRepo.stars.desc(), GithubRepo.name.asc())
    ).all()

    repos = [
        AdminGithubRepoRow(
            id=repo.id,
            name=repo.name,
            full_name=repo.full_name,
            html_url=repo.html_url,
            description=repo.description,
            language=repo.language,
            stars=repo.stars,
            forks=repo.forks,
            is_private=repo.is_private,
            is_fork=repo.is_fork,
            skills_extracted_at=repo.skills_extracted_at,
            commit_count=commit_count,
            created_at=repo.created_at,
        )
        for repo, commit_count in repo_rows
    ]

    return AdminUserGithubResponse(
        connected=True,
        connection=AdminGithubConnectionSummary(
            github_username=connection.github_username,
            github_avatar=connection.github_avatar,
            connected_at=connection.connected_at,
            last_synced_at=connection.last_synced_at,
            revoked_at=connection.revoked_at,
        ),
        repos=repos,
    )


def get_user_career_memory(
    db: Session,
    user_id: int,
) -> AdminUserCareerMemoryResponse:
    _require_user(db, user_id)

    row = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Career memory not found")

    return AdminUserCareerMemoryResponse(
        updated_at=row.updated_at,
        sources=row.sources,
        memory=row.memory,
    )


def get_user_resume_intelligence(
    db: Session,
    user_id: int,
) -> AdminUserResumeIntelligenceResponse:
    _require_user(db, user_id)

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if resume is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    if resume.intelligence is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Resume intelligence not available"
        )

    return AdminUserResumeIntelligenceResponse(
        original_filename=resume.original_filename,
        analyzed_at=resume.created_at,
        intelligence=resume.intelligence,
    )


def get_user_jobs(
    db: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
    evaluated_only: bool,
) -> AdminUserJobsResponse:
    _require_user(db, user_id)

    base = select(UserJob).where(UserJob.user_id == user_id)
    if evaluated_only:
        base = base.where(UserJob.evaluated_at.isnot(None))

    count_stmt = (
        select(func.count()).select_from(UserJob).where(UserJob.user_id == user_id)
    )
    if evaluated_only:
        count_stmt = count_stmt.where(UserJob.evaluated_at.isnot(None))
    total = db.scalar(count_stmt) or 0

    order = (
        UserJob.evaluated_at.desc().nullslast()
        if evaluated_only
        else UserJob.created_at.desc()
    )
    jobs = db.scalars(
        base.order_by(order).offset((page - 1) * page_size).limit(page_size)
    ).all()

    items = [
        AdminEvaluatedJobRow(
            id=job.id,
            external_job_id=job.external_job_id,
            title=job.title,
            employer_name=job.employer_name,
            location=job.location,
            status=job.status.value,
            match_score=job.match_score,
            match_summary=job.match_summary,
            missing_skills=job.missing_skills,
            overlap_score=job.overlap_score,
            evaluation_model=job.evaluation_model,
            evaluated_at=job.evaluated_at,
            created_at=job.created_at,
        )
        for job in jobs
    ]

    return AdminUserJobsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        evaluated_only=evaluated_only,
    )
