from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
)

from backend.app.analysis.context import FileContext
from backend.app.findings.lifecycle import FindingLifecycle
from backend.app.models.finding import (
    OWNER_MAX_LENGTH,
    FindingSource,
    FindingStatus,
    Severity,
    VerificationStatus,
)
from backend.app.models.finding_event import (
    COMMENT_MAX_LENGTH,
    NOTE_MAX_LENGTH,
    FindingEventType,
)
from backend.app.models.secret import SecretType
from backend.app.scanners.models import Liveness

_LIFECYCLE = FindingLifecycle()


def _strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


class FindingResponse(BaseModel):
    """Public API representation of a Finding. Excludes secret material."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    secret_id: UUID
    secret_type: SecretType | None = Field(
        default=None,
        validation_alias=AliasChoices(AliasPath("secret", "secret_type"), "secret_type"),
        description="Kind of secret detected; never the secret itself",
    )
    source: FindingSource
    repository: str
    file_path: str | None
    line_number: int | None
    confidence: float
    risk_score: float | None
    severity: Severity
    status: FindingStatus
    owner: str | None
    verification_status: VerificationStatus | None = Field(
        description=(
            "What rescans found since the last status change: verified (remediated and "
            "gone from the current tree), regressed (detected again after remediation and "
            "reopened) or not_detected (open, but missing from the latest scan). "
            "null when there is nothing to report"
        ),
    )
    verification_scan_id: UUID | None = Field(
        description="The scan that set verification_status",
    )
    verification_updated_at: datetime | None
    liveness: Liveness | None = Field(
        default=None,
        description=(
            "Whether the credential's provider accepted it at the last check: active, "
            "inactive or unknown. null when it was never checked (secret validation off, "
            "or no validator for this kind of credential)"
        ),
    )
    liveness_checked_at: datetime | None = None
    file_context: FileContext | None = Field(
        default=None,
        description=(
            "What kind of file it is in: test, example, documentation, ci, infrastructure, "
            "deployment, configuration, source or unknown. null for findings recorded "
            "before context analysis"
        ),
    )
    in_current_tree: bool | None = Field(
        default=None,
        description=(
            "Whether the latest scan found it in the current tree; false means it is only "
            "in Git history. null when the scanner could not tell"
        ),
    )
    commit_sha: str | None = Field(
        default=None, description="Earliest commit known to contain the secret"
    )
    commit_author: str | None = Field(default=None, description="Author of that commit")
    committed_at: datetime | None = Field(default=None, description="Date of that commit")
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def allowed_transitions(self) -> list[FindingStatus]:
        """Statuses this finding may move to next, from the lifecycle rules."""
        return list(_LIFECYCLE.allowed_transitions(self.status))


class RelatedFindingsResponse(BaseModel):
    """Other findings of the same secret value: the credential found elsewhere."""

    items: list[FindingResponse]
    total: int


class FindingListResponse(BaseModel):
    """Paginated collection of findings."""

    items: list[FindingResponse]
    total: int
    limit: int
    offset: int


class FindingStatusUpdateRequest(BaseModel):
    """Requested status change for a finding, with an optional reason."""

    model_config = ConfigDict(extra="forbid")

    status: FindingStatus
    comment: str | None = Field(default=None, max_length=COMMENT_MAX_LENGTH)

    @field_validator("comment")
    @classmethod
    def _blank_comment_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class FindingOwnerUpdateRequest(BaseModel):
    """New owner for a finding. ``null`` or an empty string clears it."""

    model_config = ConfigDict(extra="forbid")

    owner: str | None = Field(max_length=OWNER_MAX_LENGTH)

    @field_validator("owner", mode="before")
    @classmethod
    def _strip_owner(cls, value: Any) -> Any:
        return _strip(value)

    @field_validator("owner")
    @classmethod
    def _blank_owner_is_none(cls, value: str | None) -> str | None:
        return value or None


class FindingNoteCreateRequest(BaseModel):
    """A remediation note to attach to a finding."""

    model_config = ConfigDict(extra="forbid")

    note: str = Field(min_length=1, max_length=NOTE_MAX_LENGTH)

    @field_validator("note", mode="before")
    @classmethod
    def _strip_note(cls, value: Any) -> Any:
        return _strip(value)


class FindingEventResponse(BaseModel):
    """One entry in a finding's audit trail."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    finding_id: UUID
    type: FindingEventType = Field(validation_alias="event_type")
    actor: str = Field(description="User email, 'system', or 'scan:<scan id>' for rescans")
    comment: str | None = Field(description="Status change comment, or the note text")
    from_status: FindingStatus | None
    to_status: FindingStatus | None
    from_owner: str | None
    to_owner: str | None
    from_verification: VerificationStatus | None
    to_verification: VerificationStatus | None
    created_at: datetime


class FindingEventListResponse(BaseModel):
    """A finding's audit trail, newest event first."""

    items: list[FindingEventResponse]


class FindingTargetCount(BaseModel):
    target_id: str
    count: int


class FindingSummaryResponse(BaseModel):
    total: int
    by_severity: dict[Severity, int]
    by_status: dict[FindingStatus, int]
    by_target: list[FindingTargetCount]


class FindingTrendDay(BaseModel):
    date: date
    opened: int
    """Findings first detected that day."""
    resolved: int
    """Open findings marked remediated or false positive that day."""
    reopened: int
    """Resolved findings opened again that day, by a person or a rescan."""
    open: int
    """Findings open (discovered or confirmed) at the end of the day, UTC."""


class FindingTrendsResponse(BaseModel):
    days: list[FindingTrendDay]


class RemediationResponse(BaseModel):
    """How to fix a finding, from its secret type and where it stands (#129)."""

    finding_id: UUID
    secret_type: SecretType
    title: str
    summary: str
    steps: list[str]
