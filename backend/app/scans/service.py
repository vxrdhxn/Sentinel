"""Application service behind the scan execution API.

HTTP route -> ScanService -> ScanOrchestrator -> Scanner -> normalization -> risk scoring

The service owns the scan job lifecycle (pending -> running -> completed | failed) and
records it in a ``ScanStore``. It contains no HTTP, scanner-specific, risk-scoring or
database logic.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.risk.models import ExposureLevel, RiskSource
from backend.app.scanners.models import ScanInput
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.orchestrator import (
    ScanOrchestrationError,
    ScanOrchestrationResult,
    ScanOrchestrator,
    ScanRequest,
)
from backend.app.scans.store import ScanRecord, ScanStore

logger = logging.getLogger(__name__)

GENERIC_SCAN_ERROR = "scan execution failed"


class StartScanCommand(BaseModel):
    """Everything needed to start a scan, independent of the HTTP request shape."""

    model_config = ConfigDict(frozen=True)

    target_id: str = Field(min_length=1)
    repository_path: str = Field(min_length=1)
    scan_history: bool = False
    source: RiskSource = RiskSource.GIT
    exposure: ExposureLevel = ExposureLevel.INTERNAL
    high_impact_resource: bool = False


class ScanNotFoundError(Exception):
    """Raised when a scan ID does not refer to a known scan."""


class ScanService:
    def __init__(
        self,
        orchestrator: ScanOrchestrator,
        store: ScanStore,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._store = store
        self._clock = clock or (lambda: datetime.now(UTC))

    def create_scan(self, command: StartScanCommand) -> ScanRecord:
        """Register a new scan in the pending state without running it."""
        job = ScanJob(target_id=command.target_id)
        record = ScanRecord(job=job, execution=ScanExecution(scan_id=job.id))
        self._store.save(record)
        logger.info("Scan %s created for target %s", job.id, command.target_id)
        return record

    def execute_scan(self, scan_id: UUID, command: StartScanCommand) -> ScanRecord:
        """Run a pending scan to completion. Failures are recorded, never raised."""
        record = self.get_scan(scan_id)
        record = self._transition(
            record,
            ScanExecutionStatus.RUNNING,
            started_at=self._clock(),
        )

        try:
            result = self._orchestrator.run(self._build_request(command))
        except ScanOrchestrationError as exc:
            # Orchestration errors carry generic, sanitized messages by design.
            return self._fail(record, str(exc) or GENERIC_SCAN_ERROR)
        except Exception as exc:
            logger.error("Unexpected scan failure for %s (%s)", scan_id, type(exc).__name__)
            return self._fail(record, GENERIC_SCAN_ERROR)

        return self._complete(record, result)

    def get_scan(self, scan_id: UUID) -> ScanRecord:
        record = self._store.get(scan_id)
        if record is None:
            raise ScanNotFoundError(str(scan_id))
        return record

    def _complete(self, record: ScanRecord, result: ScanOrchestrationResult) -> ScanRecord:
        record = self._transition(
            record,
            ScanExecutionStatus.COMPLETED,
            completed_at=self._clock(),
            finding_count=result.finding_count,
        )
        logger.info("Scan %s completed with %d finding(s)", record.job.id, result.finding_count)
        return record

    def _fail(self, record: ScanRecord, error: str) -> ScanRecord:
        record = self._transition(
            record,
            ScanExecutionStatus.FAILED,
            failed_at=self._clock(),
            error=error,
        )
        logger.warning("Scan %s failed", record.job.id)
        return record

    def _transition(
        self,
        record: ScanRecord,
        status: ScanExecutionStatus,
        **changes: Any,
    ) -> ScanRecord:
        updated = ScanRecord(
            job=record.job.model_copy(update={"status": status}),
            execution=ScanExecution.model_validate(
                {**record.execution.model_dump(), **changes, "status": status}
            ),
        )
        self._store.save(updated)
        return updated

    @staticmethod
    def _build_request(command: StartScanCommand) -> ScanRequest:
        return ScanRequest(
            scan_input=ScanInput(
                target_id=command.target_id,
                content="",
                extra={
                    "repository_path": command.repository_path,
                    "scan_history": command.scan_history,
                },
            ),
            source=command.source,
            exposure=command.exposure,
            high_impact_resource=command.high_impact_resource,
        )
