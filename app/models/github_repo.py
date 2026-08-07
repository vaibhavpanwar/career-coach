from datetime import datetime
from typing import TYPE_CHECKING, Any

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
from app.models.github_commit import GithubCommit

if TYPE_CHECKING:
    from app.models.user import User


class GithubRepo(Base):
    __tablename__ = "github_repos"
    __table_args__ = (
        UniqueConstraint("user_id", "github_repo_id", name="uq_user_github_repo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    github_repo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(512), nullable=False)
    html_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str | None] = mapped_column(String(128), nullable=True)
    stars: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    forks: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_private: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    pushed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_fork: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    manifests: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    size_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    topics: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)
    default_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    skills_extracted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    languages: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    readme_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="github_repos")
    commits: Mapped[list["GithubCommit"]] = relationship(
        back_populates="repo",
        cascade="all, delete-orphan",
    )
