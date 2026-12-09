from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class ScanExecutionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_finished(self) -> bool:
        return self in _FINISHED


_FINISHED = frozenset(
    {
        ScanExecutionStatus.COMPLETED,
        ScanExecutionStatus.FAILED,
        ScanExecutionStatus.CANCELLED,
    }
)


class ScanJob(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    target_id: str = Field(min_length=1)
    status: ScanExecutionStatus = ScanExecutionStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("created_at")
    @classmethod
    def validate_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class ScanExecution(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    scan_id: UUID
    status: ScanExecutionStatus = ScanExecutionStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    failed_at: datetime | None = None
    cancelled_at: datetime | None = None
    finding_count: int = Field(default=0, ge=0)
    error: str | None = None
    # The exposure the scan's findings were scored with, where it came from
    # ("requested", "detected" or "default") and why (exposure analysis).
    exposure: str | None = None
    exposure_source: str | None = None
    exposure_reason: str | None = Field(default=None, max_length=300)

    @field_validator("started_at", "completed_at", "failed_at", "cancelled_at")
    @classmethod
    def validate_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
