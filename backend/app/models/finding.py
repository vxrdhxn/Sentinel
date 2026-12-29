from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import WorkspaceOwned
from backend.app.scanners.models import Liveness

if TYPE_CHECKING:
    from backend.app.models.secret import Secret


OWNER_MAX_LENGTH = 100


class FindingSource(StrEnum):
    GIT = "git"
    KUBERNETES = "kubernetes"
    CLOUD = "cloud"
    CICD = "cicd"


class FindingStatus(StrEnum):
    DISCOVERED = "discovered"
    CONFIRMED = "confirmed"
    FALSE_POSITIVE = "false_positive"
    REMEDIATED = "remediated"


class VerificationStatus(StrEnum):
    """What rescans found out about a finding (#98). Set only by scans.

    ``verified``: remediated, and no longer in the target's current tree.
    ``regressed``: was remediated, then detected in the current tree again; reopened.
    ``not_detected``: still open, but the latest scan did not detect it.
    """

    VERIFIED = "verified"
    REGRESSED = "regressed"
    NOT_DETECTED = "not_detected"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Finding(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    __tablename__ = "findings"
    __table_args__ = (
        # Target ids are only unique inside a workspace.
        ForeignKeyConstraint(
            ["workspace_id", "target_id"],
            ["repository_targets.workspace_id", "repository_targets.id"],
            name="fk_findings_target",
        ),
    )

    secret_id: Mapped[UUID] = mapped_column(
        ForeignKey("secrets.id"),
        nullable=False,
        index=True,
    )
    target_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    # Most recent scan that detected this finding; NULL for findings recorded outside a scan.
    last_scan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("scan_jobs.id"),
        nullable=True,
        index=True,
    )
    source: Mapped[FindingSource] = mapped_column(String(30), nullable=False)
    repository: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(1000))
    line_number: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float | None] = mapped_column(Float)
    severity: Mapped[Severity] = mapped_column(String(20), nullable=False)
    status: Mapped[FindingStatus] = mapped_column(String(30), nullable=False)
    # Team or person responsible for remediation; free text until users exist (#61).
    owner: Mapped[str | None] = mapped_column(String(OWNER_MAX_LENGTH), index=True)
    # Set by rescans; NULL when there is nothing to report. A manual status change clears
    # all three, so they always describe what scans found since the last human decision.
    verification_status: Mapped[VerificationStatus | None] = mapped_column(
        String(30),
        index=True,
    )
    verification_scan_id: Mapped[UUID | None] = mapped_column(ForeignKey("scan_jobs.id"))
    verification_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Whether the provider accepted the credential at the last check (#156); NULL when it
    # has never been checked. A scan that does not check leaves the last result in place.
    liveness: Mapped[Liveness | None] = mapped_column(String(20), index=True)
    liveness_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Context analysis (backend/app/analysis/context.py), refreshed by every scan.
    file_context: Mapped[str | None] = mapped_column(String(30), index=True)
    # Whether the latest scan saw it in the current tree; False: only in history.
    in_current_tree: Mapped[bool | None] = mapped_column(Boolean)
    # The earliest commit known to contain it: who introduced it, and when.
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    commit_author: Mapped[str | None] = mapped_column(String(200))
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Keyed hash of the secret value; equal values in other findings are the same secret.
    value_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)

    # selectin: loaded in one extra query per batch, which also works with FOR UPDATE.
    secret: Mapped["Secret"] = relationship(back_populates="findings", lazy="selectin")
