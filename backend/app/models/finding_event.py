"""Append-only audit trail of changes made to a finding.

Each row records one change (currently: a status transition) together with who
made it and an optional comment. Events are never updated or deleted by the
application, so the table can be read as the finding's history.
"""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, UUIDMixin
from backend.app.models.finding import FindingStatus

SYSTEM_ACTOR = "system"
"""Actor recorded for changes until authentication exists (see #61 / #70)."""

COMMENT_MAX_LENGTH = 2000


class FindingEventType(StrEnum):
    STATUS_CHANGED = "status_changed"


class FindingEvent(UUIDMixin, Base):
    __tablename__ = "finding_events"

    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("findings.id"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[FindingEventType] = mapped_column(String(30), nullable=False)
    # Only set for status_changed events; other event types leave them empty.
    from_status: Mapped[FindingStatus | None] = mapped_column(String(30))
    to_status: Mapped[FindingStatus | None] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
