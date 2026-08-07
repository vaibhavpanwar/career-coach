from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.resume import Resume
    from app.models.career_memory import CareerMemory
    from app.models.github_connection import GithubConnection
    from app.models.github_repo import GithubRepo
    from app.models.user_job import UserJob
    from app.models.mentor import MentorConversation
    from app.models.background_job import BackgroundJob


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    profile: Mapped["Profile | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    resume: Mapped["Resume | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    github_connection: Mapped["GithubConnection | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    github_repos: Mapped[list["GithubRepo"]] = relationship(
        back_populates="user",
    )
    career_memory: Mapped["CareerMemory | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    jobs: Mapped[list["UserJob"]] = relationship(
        back_populates="user",
    )
    mentor_conversations: Mapped[list["MentorConversation"]] = relationship(
        back_populates="user",
    )
    background_jobs: Mapped[list["BackgroundJob"]] = relationship(
        back_populates="user",
    )
