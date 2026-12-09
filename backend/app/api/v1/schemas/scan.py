from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from backend.app.analysis.exposure import ExposureSource
from backend.app.risk.models import ExposureLevel
from backend.app.scans.configuration import DEFAULT_SCANNERS, ScanConfiguration, ScanOptions
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.store import ScanRecord


class ScanCreateRequest(BaseModel):
    """Request body for starting a scan of a registered repository target."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    target_id: str = Field(min_length=1, max_length=128)
    scanners: tuple[str, ...] = DEFAULT_SCANNERS
    options: ScanOptions = Field(default_factory=ScanOptions)
    exposure: ExposureLevel | None = Field(
        default=None,
        description=(
            "Who can read the repository: local, internal or public. Omit to let Sentinel "
            "work it out (public GitHub, GitLab and Bitbucket repositories are detected)"
        ),
    )
    high_impact_resource: bool = False

    @model_validator(mode="after")
    def validate_configuration(self) -> ScanCreateRequest:
        # Reuse the domain rules so invalid configurations are rejected with 422.
        configuration = self.to_configuration()
        object.__setattr__(self, "scanners", configuration.scanners)
        return self

    def to_configuration(self) -> ScanConfiguration:
        try:
            return ScanConfiguration(
                target_id=self.target_id,
                scanners=self.scanners,
                options=self.options,
            )
        except ValidationError as exc:
            raise ValueError(
                "; ".join(str(error["msg"]) for error in exc.errors(include_url=False))
            ) from None


class ScanResponse(BaseModel):
    """Returned when a scan is accepted. Never echoes the repository location."""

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

    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    failed_at: datetime | None
    cancelled_at: datetime | None
    finding_count: int
    error: str | None
    exposure: ExposureLevel | None = Field(
        default=None,
        description="The exposure the findings were scored with; null until the scan runs",
    )
    exposure_source: ExposureSource | None = Field(
        default=None,
        description=(
            "requested (set when the scan was started), detected (worked out by exposure "
            "analysis) or default (could not be determined, so internal was assumed)"
        ),
    )
    exposure_reason: str | None = Field(default=None, description="Why, in a sentence")

    @classmethod
    def from_record(cls, record: ScanRecord) -> ScanStatusResponse:
        execution = record.execution
        return cls(
            scan_id=record.job.id,
            execution_id=execution.id,
            target_id=record.job.target_id,
            status=execution.status,
            created_at=record.job.created_at,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            failed_at=execution.failed_at,
            cancelled_at=execution.cancelled_at,
            finding_count=execution.finding_count,
            error=execution.error,
            exposure=ExposureLevel(execution.exposure) if execution.exposure else None,
            exposure_source=(
                ExposureSource(execution.exposure_source) if execution.exposure_source else None
            ),
            exposure_reason=execution.exposure_reason,
        )


class PlatformCheckResponse(BaseModel):
    """The Git platform event that started a scan, and the status reported back."""

    model_config = ConfigDict(from_attributes=True)

    platform: str = Field(description="github, gitlab or bitbucket")
    repository: str = Field(description="owner/name on the platform")
    branch: str
    commit_sha: str
    pull_request: int | None = Field(description="Pull or merge request number, if any")
    state: str = Field(description="pending, success, failure or error")
    description: str | None
    reported_at: datetime | None = Field(description="When the platform last accepted it")
    report_error: str | None = Field(
        description="Why the last report was not accepted, e.g. 'HTTP 403' or 'no token'"
    )


class ScanListResponse(BaseModel):
    """Paginated scan history, newest first."""

    items: list[ScanStatusResponse]
    total: int
    limit: int
    offset: int
