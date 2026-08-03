from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class LLMCallStatus(str, Enum):
    OK = "ok"
    ERROR = "error"


class LLMCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    request_id: Mapped[str | None] = mapped_column(String(32), index=True)

    feature: Mapped[str] = mapped_column(String(50), index=True)
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    model: Mapped[str] = mapped_column(String(100))

    status: Mapped[LLMCallStatus] = mapped_column(
        SqlEnum(LLMCallStatus, name="llm_call_status")
    )
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)

    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )

    user: Mapped["User | None"] = relationship()
    payload: Mapped["LLMCallPayload | None"] = relationship(
        back_populates="call",
        cascade="all, delete-orphan",
        uselist=False,
    )


class LLMCallPayload(Base):
    __tablename__ = "llm_call_payloads"

    llm_call_id: Mapped[int] = mapped_column(
        ForeignKey("llm_calls.id", ondelete="CASCADE"),
        primary_key=True,
    )
    messages: Mapped[list[Any]] = mapped_column(JSONB)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    call: Mapped["LLMCall"] = relationship(back_populates="payload")
