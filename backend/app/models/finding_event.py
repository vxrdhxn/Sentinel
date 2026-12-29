"""Append-only audit trail of changes made to a finding.

Each row records one change (a status transition, an owner change or a
remediation note) together with who made it and an optional comment. Events
are never updated or deleted by the application, so the table can be read as
the finding's history.
"""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, UUIDMixin
from backend.app.models.finding import OWNER_MAX_LENGTH, FindingStatus, VerificationStatus
from backend.app.models.workspace import WorkspaceOwned

SYSTEM_ACTOR = "system"
# Owner changes made from the scanned repository's CODEOWNERS file (#131).
CODEOWNERS_ACTOR = "codeowners"
"""Actor recorded for changes until authentication exists (see #61 / #70)."""

COMMENT_MAX_LENGTH = 2000
NOTE_MAX_LENGTH = 2000


class FindingEventType(StrEnum):
    STATUS_CHANGED = "status_changed"
    OWNER_CHANGED = "owner_changed"
    NOTE_ADDED = "note_added"
    # Recorded by a rescan (#98), with the scan as actor. May also change the status
    # (a regression reopens the finding).
    VERIFICATION_CHANGED = "verification_changed"


class FindingEvent(UUIDMixin, WorkspaceOwned, Base):
    __tablename__ = "finding_events"

    finding_id: Mapped[UUID] = mapped_column(
        ForeignKey("findings.id"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[FindingEventType] = mapped_column(String(30), nullable=False)
    # Only set for status_changed events.
    from_status: Mapped[FindingStatus | None] = mapped_column(String(30))
    to_status: Mapped[FindingStatus | None] = mapped_column(String(30))
    # Only set for owner_changed events; None means "no owner".
    from_owner: Mapped[str | None] = mapped_column(String(OWNER_MAX_LENGTH))
    to_owner: Mapped[str | None] = mapped_column(String(OWNER_MAX_LENGTH))
    # Set when the verification state changes: by a rescan, or cleared by a status change.
    from_verification: Mapped[VerificationStatus | None] = mapped_column(String(30))
    to_verification: Mapped[VerificationStatus | None] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    # Status change comment, or the note text for note_added events.
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
