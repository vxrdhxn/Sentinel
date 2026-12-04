from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.models.finding import FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import COMMENT_MAX_LENGTH, FindingEventType


class FindingResponse(BaseModel):
    """Public API representation of a Finding. Excludes secret material."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    secret_id: UUID
    source: FindingSource
    repository: str
    file_path: str | None
    line_number: int | None
    confidence: float
    risk_score: float | None
    severity: Severity
    status: FindingStatus
    created_at: datetime
    updated_at: datetime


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


class FindingEventResponse(BaseModel):
    """One entry in a finding's audit trail."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: FindingEventType
    from_status: FindingStatus | None
    to_status: FindingStatus | None
    actor: str
    comment: str | None
    created_at: datetime


class FindingEventListResponse(BaseModel):
    """A finding's audit trail, oldest event first."""

    items: list[FindingEventResponse]
