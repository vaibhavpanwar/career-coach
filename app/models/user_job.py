from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Enum as SqlEnum, Index, Numeric
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class JobStatus(str, Enum):
    """Pipeline statuses. Search hits start as recommended; user promotes to saved."""

    RECOMMENDED = "recommended"
    NO_RESPONSE = "no response"
    SAVED = "saved"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


# Explicit pipeline (user bookmarked / tracking) — excludes search feed.
PIPELINE_STATUSES = (
    JobStatus.NO_RESPONSE,
    JobStatus.SAVED,
    JobStatus.APPLIED,
    JobStatus.SCREENING,
    JobStatus.INTERVIEW,
    JobStatus.OFFER,
    JobStatus.REJECTED,
    JobStatus.WITHDRAWN,
)


class UserJob(Base):
    __tablename__ = "user_jobs"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "external_job_id",
            name="uq_user_jobs_user_external_job",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    external_job_id: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(255))
    employer_name: Mapped[str | None] = mapped_column(String(255))
    employer_logo: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    apply_link: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[str | None] = mapped_column(String(50))
    is_remote: Mapped[bool | None] = mapped_column(Boolean)

    status: Mapped[JobStatus] = mapped_column(
        SqlEnum(JobStatus, name="job_status"),
        default=JobStatus.RECOMMENDED,
    )

    # AI Evaluation columns
    match_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_skills: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)
    recommendations: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="jsearch",
        server_default="jsearch",
    )
    job_posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    job_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    salary_period: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # skill_ids from description match — filled in ranking step
    required_skill_ids: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)
    # deterministic; NOT the LLM match_score
    overlap_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    evaluation_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    evaluation_prompt_version: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
    user: Mapped["User"] = relationship(back_populates="jobs")


class JobSearch(Base):
    __tablename__ = "job_searches"
    __table_args__ = (
        Index("ix_job_searches_user_created", "user_id", "created_at"),
        Index(
            "ix_job_searches_user_query_country_created",
            "user_id",
            "query",
            "country",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    query: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str] = mapped_column(String(2), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Cached RankedJobItem list for short TTL / stale fallback
    results: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
