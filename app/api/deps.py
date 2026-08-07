from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.core.config import settings
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.database.session import get_db
from app.models.llm_call import LLMCall
from app.schemas.auth import UserResponse


def check_llm_budget(
    user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    limiter.check(
        f"llm:{user.id}",
        limit=settings.rate_limit_llm_per_minute,
    )

    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    spent = db.scalar(
        select(func.coalesce(func.sum(LLMCall.cost_usd), 0)).where(
            LLMCall.user_id == user.id,
            LLMCall.created_at >= start_of_day,
        )
    )
    spent = Decimal(str(spent or 0))
    budget = Decimal(str(settings.llm_daily_budget_usd))

    if spent >= budget:
        raise AppError(
            "Daily LLM budget exceeded. Try again tomorrow.",
            code="LLM_BUDGET_EXCEEDED",
            status_code=429,
            details={
                "spent_usd": float(spent),
                "budget_usd": float(budget),
                "resets_at": (start_of_day + timedelta(days=1)).isoformat(),
            },
        )

    return user
