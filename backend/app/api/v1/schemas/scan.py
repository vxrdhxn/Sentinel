from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.risk.models import ExposureLevel, RiskSource
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.store import ScanRecord


class ScanCreateRequest(BaseModel):
    """Request body for starting a scan."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    target_id: str = Field(min_length=1, max_length=500)
    repository_path: str = Field(min_length=1, max_length=1000)
    scan_history: bool = False
    source: RiskSource = RiskSource.GIT
    exposure: ExposureLevel = ExposureLevel.INTERNAL
    high_impact_resource: bool = False

    @field_validator("target_id", "repository_path")
    @classmethod
    def reject_control_characters(cls, value: str) -> str:
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("must not contain control characters")
        return value


class ScanResponse(BaseModel):
    """Returned when a scan is accepted. Never echoes the repository path."""

    scan_id: UUID
    execution_id: UUID
    target_id: str
    status: ScanExecutionStatus

    @classmethod
    def from_record(cls, record: ScanRecord) -> ScanResponse:
        return cls(
            scan_id=record.job.id,
            execution_id=record.execution.id,
            target_id=record.job.target_id,
            status=record.execution.status,
        )


class ScanStatusResponse(ScanResponse):
    """Current state of a scan execution. Contains no scanner output or secret material."""

    started_at: datetime | None
    completed_at: datetime | None
    failed_at: datetime | None
    finding_count: int
    error: str | None

    @classmethod
    def from_record(cls, record: ScanRecord) -> ScanStatusResponse:
        execution = record.execution
        return cls(
            scan_id=record.job.id,
            execution_id=execution.id,
            target_id=record.job.target_id,
            status=execution.status,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            failed_at=execution.failed_at,
            finding_count=execution.finding_count,
            error=execution.error,
        )
