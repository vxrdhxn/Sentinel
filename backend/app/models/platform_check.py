from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import WorkspaceOwned


class PlatformCheck(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    """A scan started by a Git platform event, and the commit status reported for it."""

    __tablename__ = "platform_checks"

    scan_id: Mapped[UUID] = mapped_column(
        ForeignKey("scan_jobs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    repository: Mapped[str] = mapped_column(String(500), nullable=False)
    # How the platform's status API addresses the repository (GitLab: project id).
    status_path: Mapped[str] = mapped_column(String(500), nullable=False)
    branch: Mapped[str] = mapped_column(String(255), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    pull_request: Mapped[int | None] = mapped_column(Integer)
    # pending, success, failure or error: the last state Sentinel reported.
    state: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(140))
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Why the last report failed (status code or error type); never a token.
    report_error: Mapped[str | None] = mapped_column(String(200))
