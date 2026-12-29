from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base
from backend.app.models.workspace import WorkspaceOwned


class ScanJobRecord(WorkspaceOwned, Base):
    """A requested scan of one repository target."""

    __tablename__ = "scan_jobs"
    __table_args__ = (
        # Scan history is listed newest first, optionally filtered by target or status.
        Index("ix_scan_jobs_created_at_id", "created_at", "id"),
        # Target ids are only unique inside a workspace.
        ForeignKeyConstraint(
            ["workspace_id", "target_id"],
            ["repository_targets.workspace_id", "repository_targets.id"],
            name="fk_scan_jobs_target",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    target_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    execution: Mapped["ScanExecutionRecord"] = relationship(
        back_populates="job",
        uselist=False,
        lazy="joined",
    )


class ScanExecutionRecord(WorkspaceOwned, Base):
    """The run of a scan job. One per job until retries exist."""

    __tablename__ = "scan_executions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    scan_id: Mapped[UUID] = mapped_column(
        ForeignKey("scan_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finding_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    exposure: Mapped[str | None] = mapped_column(String(20))
    exposure_source: Mapped[str | None] = mapped_column(String(20))
    exposure_reason: Mapped[str | None] = mapped_column(String(300))

    job: Mapped[ScanJobRecord] = relationship(back_populates="execution")
