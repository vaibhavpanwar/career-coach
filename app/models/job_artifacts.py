from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class JobArtifact(Base):
    __tablename__ = "job_artifacts"
    __table_args__ = (
        UniqueConstraint(
            "user_job_id",
            "kind",
            "input_fingerprint",
            name="uq_job_artifacts_job_kind_fingerprint",
        ),
        Index(
            "ix_job_artifacts_job_kind_created",
            "user_job_id",
            "kind",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_job_id: Mapped[int] = mapped_column(
        ForeignKey("user_jobs.id", ondelete="CASCADE"),
        index=True,
    )
    # resume_bullets | gap_plan | cover_note | evaluation
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
