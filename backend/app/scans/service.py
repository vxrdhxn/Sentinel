"""Application service behind the scan execution API.

HTTP route -> ScanService -> ScanOrchestrator -> selected Scanner(s) -> normalization
-> risk scoring -> FindingRecorder (persistence)

The service owns the scan job lifecycle (pending -> running -> completed | failed) and
records it in a ``ScanStore``. A scan only completes once its findings have been
recorded. A pending or running scan can be cancelled (#113); every transition is a
conditional save, so the background run never overwrites a cancellation. It contains
no HTTP, scanner-specific, risk-scoring or database logic.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import BoundedSemaphore
from typing import Any, Protocol
from uuid import UUID

from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, ConfigDict

from backend.app.analysis.exposure import ExposureAnalyzer, ExposureAssessment, ExposureSource
from backend.app.config import settings
from backend.app.findings.models import NormalizedFinding
from backend.app.findings.persistence import FindingPersistenceError
from backend.app.metrics import record_scan
from backend.app.models.finding import FindingSource
from backend.app.risk.models import ExposureLevel, RiskScoreResult
from backend.app.scans.configuration import ScanConfiguration, ScanConfigurationError
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.orchestrator import (
    ScanOrchestrationError,
    ScanOrchestrationResult,
    ScanOrchestrator,
)
from backend.app.scans.store import ScanRecord, ScanStore
from backend.app.targets.models import RepositoryTarget
from backend.app.tracing import span

logger = logging.getLogger(__name__)

GENERIC_SCAN_ERROR = "scan execution failed"
PERSISTENCE_ERROR = "finding persistence failed"
_SCAN_SEMAPHORE = BoundedSemaphore(settings.max_concurrent_scans)


class StartScanCommand(BaseModel):
    """Everything needed to start a scan, independent of the HTTP request shape."""

    model_config = ConfigDict(frozen=True)

    target: RepositoryTarget
    configuration: ScanConfiguration
    # None: let exposure analysis decide (backend/app/analysis/exposure.py).
    exposure: ExposureLevel | None = None
    high_impact_resource: bool = False

    @property
    def target_id(self) -> str:
        return self.target.id


@dataclass(frozen=True)
class ScanFilters:
    target_id: str | None = None
    status: ScanExecutionStatus | None = None


@dataclass(frozen=True)
class ScanPage:
    items: list[ScanRecord]
    total: int
    limit: int
    offset: int


class FindingRecorder(Protocol):
    def record(
        self,
        items: Iterable[tuple[NormalizedFinding, RiskScoreResult]],
        *,
        target_id: str | None = None,
        scan_id: UUID | None = None,
        complete: bool = True,
        source: FindingSource | None = None,
    ) -> Any: ...


class ScanNotifier(Protocol):
    def scan_finished(self, record: ScanRecord) -> None:
        """Called once a scan has completed or failed. Must not raise."""


class NullScanNotifier:
    def scan_finished(self, record: ScanRecord) -> None:
        return None


class NullFindingRecorder:
    def record(
        self,
        items: Iterable[tuple[NormalizedFinding, RiskScoreResult]],
        *,
        target_id: str | None = None,
        scan_id: UUID | None = None,
        complete: bool = True,
        source: FindingSource | None = None,
    ) -> list[Any]:
        return []


class ScanNotFoundError(Exception):
    """Raised when a scan ID does not refer to a known scan."""


class ScanNotCancellableError(Exception):
    """Raised when a scan has already finished and so cannot be cancelled."""


class InvalidScanRequestError(Exception):
    """Raised when a scan cannot be started. The message is safe to show to clients."""


class TooManyScansError(InvalidScanRequestError):
    """Raised when a workspace already has as many unfinished scans as it may."""


class ScanService:
    def __init__(
        self,
        orchestrator: ScanOrchestrator,
        store: ScanStore,
        recorder: FindingRecorder | None = None,
        clock: Callable[[], datetime] | None = None,
        semaphore: BoundedSemaphore | None = None,
        notifier: ScanNotifier | None = None,
        exposure_analyzer: ExposureAnalyzer | None = None,
        max_unfinished: int | None = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._store = store
        self._recorder = recorder or NullFindingRecorder()
        self._clock = clock or (lambda: datetime.now(UTC))
        self._semaphore = semaphore if semaphore is not None else _SCAN_SEMAPHORE
        self._notifier = notifier or NullScanNotifier()
        self._exposure = exposure_analyzer or ExposureAnalyzer()
        # Pending and running scans the store's workspace may have; None: no limit.
        self._max_unfinished = max_unfinished

    def create_scan(self, command: StartScanCommand) -> ScanRecord:
        """Validate the command and register a new scan in the pending state without running it."""
        try:
            self._orchestrator.check_configuration(command.target, command.configuration)
        except ScanConfigurationError as exc:
            raise InvalidScanRequestError(str(exc)) from None

        if self._max_unfinished is not None:
            unfinished = sum(
                self._store.list(status=status, limit=1)[1]
                for status in (ScanExecutionStatus.PENDING, ScanExecutionStatus.RUNNING)
            )
            if unfinished >= self._max_unfinished:
                raise TooManyScansError(
                    "Your earlier scan has not finished yet; wait for it or cancel it"
                )

        job = ScanJob(target_id=command.target_id, created_at=self._clock())
        record = ScanRecord(job=job, execution=ScanExecution(scan_id=job.id))
        self._store.save(record)
        logger.info("Scan %s created for target %s", job.id, command.target_id)
        return record

    def execute_scan(self, scan_id: UUID, command: StartScanCommand) -> ScanRecord:
        """Run a pending scan to completion. Scanner failures are recorded, not raised.

        A scan cancelled before or while it runs is left cancelled, and its findings are
        not recorded. A ``ScanStoreError`` still propagates: the scan's state cannot be
        recorded, and startup recovery fails any scan it leaves unfinished.
        """
        # The root of the scan's trace (#158); the outcome is recorded on it.
        with span(
            "scan.execute",
            **{"sentinel.scan.id": str(scan_id), "sentinel.target.id": command.target_id},
        ) as current:
            record = self._execute_scan(scan_id, command)
            execution = record.execution
            current.set_attribute("sentinel.scan.status", execution.status.value)
            current.set_attribute("sentinel.scan.finding_count", execution.finding_count or 0)
            if execution.status is ScanExecutionStatus.FAILED:
                # The recorded error is one of the service's fixed, safe messages.
                current.set_attribute("sentinel.scan.error", execution.error or "")
                current.set_status(Status(StatusCode.ERROR))
            return record

    def _execute_scan(self, scan_id: UUID, command: StartScanCommand) -> ScanRecord:
        record = self.get_scan(scan_id)
        if record.execution.status is not ScanExecutionStatus.PENDING:
            # Cancelled before the background task started.
            return record

        if not self._semaphore.acquire(blocking=False):
            return self._fail(record, "maximum concurrent scans reached")

        try:
            exposure = self._assess_exposure(command)
            running = self._transition(
                record,
                ScanExecutionStatus.RUNNING,
                started_at=self._clock(),
                exposure=exposure.level.value,
                exposure_source=exposure.source.value,
                exposure_reason=exposure.reason,
            )
            if running is None:
                return self.get_scan(scan_id)
            record = running

            try:
                result = self._orchestrator.run_configured(
                    command.target,
                    command.configuration,
                    exposure=exposure.level,
                    high_impact_resource=command.high_impact_resource,
                )
                if self._was_cancelled(scan_id):
                    logger.info("Scan %s was cancelled; discarding its results", scan_id)
                    return self.get_scan(scan_id)
                with span(
                    "scan.record_findings",
                    **{"sentinel.scan.finding_count": result.finding_count},
                ):
                    self._recorder.record(
                        ((item.finding, item.risk) for item in result.findings),
                        target_id=result.target_id,
                        scan_id=record.job.id,
                        # Truncated results say nothing about what is absent (#98), and
                        # a branch scan says nothing about the target's default branch.
                        complete=not result.truncated
                        and command.configuration.options.branch is None,
                        source=FindingSource(result.source.value),
                    )
            except ScanOrchestrationError as exc:
                return self._fail(record, str(exc) or GENERIC_SCAN_ERROR)
            except FindingPersistenceError:
                return self._fail(record, PERSISTENCE_ERROR)
            except Exception as exc:
                logger.error(
                    "Unexpected scan failure for %s (%s)",
                    scan_id,
                    type(exc).__name__,
                )
                return self._fail(record, GENERIC_SCAN_ERROR)

            return self._complete(record, result)
        finally:
            self._semaphore.release()

    def cancel_scan(self, scan_id: UUID) -> ScanRecord:
        """Cancel a pending or running scan.

        Raises ``ScanNotFoundError`` for an unknown scan and ``ScanNotCancellableError``
        for one that has already finished. A scanner process that is already running is
        left to finish; its results are discarded.
        """
        # The background run may move the scan on between the read and the write;
        # retry so a pending scan that just started running is still cancelled.
        for _ in range(3):
            record = self.get_scan(scan_id)
            if record.execution.status.is_finished:
                raise ScanNotCancellableError(f"scan is already {record.execution.status}")
            cancelled = self._transition(
                record,
                ScanExecutionStatus.CANCELLED,
                cancelled_at=self._clock(),
            )
            if cancelled is not None:
                self._record_metrics(cancelled)
                logger.info("Scan %s cancelled", scan_id)
                return cancelled
        record = self.get_scan(scan_id)
        raise ScanNotCancellableError(f"scan is already {record.execution.status}")

    def get_scan(self, scan_id: UUID) -> ScanRecord:
        record = self._store.get(scan_id)
        if record is None:
            raise ScanNotFoundError(str(scan_id))
        return record

    def list_scans(
        self,
        filters: ScanFilters | None = None,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> ScanPage:
        """Return scan history, newest first."""
        filters = filters or ScanFilters()
        items, total = self._store.list(
            target_id=filters.target_id,
            status=filters.status,
            limit=limit,
            offset=offset,
        )
        return ScanPage(items=items, total=total, limit=limit, offset=offset)

    def _complete(self, record: ScanRecord, result: ScanOrchestrationResult) -> ScanRecord:
        updated = self._transition(
            record,
            ScanExecutionStatus.COMPLETED,
            completed_at=self._clock(),
            finding_count=result.finding_count,
        )
        if updated is None:
            return self.get_scan(record.job.id)
        self._record_metrics(updated)
        logger.info("Scan %s completed with %d finding(s)", record.job.id, result.finding_count)
        self._notify(updated)
        return updated

    def _fail(self, record: ScanRecord, error: str) -> ScanRecord:
        updated = self._transition(
            record,
            ScanExecutionStatus.FAILED,
            failed_at=self._clock(),
            error=error,
        )
        if updated is None:
            return self.get_scan(record.job.id)
        self._record_metrics(updated)
        logger.warning("Scan %s failed", record.job.id)
        self._notify(updated)
        return updated

    def _assess_exposure(self, command: StartScanCommand) -> ExposureAssessment:
        """The exposure to score with. Analysis problems never fail the scan."""
        try:
            with span("scan.exposure") as current:
                assessment = self._exposure.assess(command.target, command.exposure)
                current.set_attribute("sentinel.scan.exposure", assessment.level.value)
                return assessment
        except Exception as exc:  # noqa: BLE001
            logger.error("Exposure analysis failed (%s)", type(exc).__name__)
            return ExposureAssessment(
                ExposureLevel.INTERNAL,
                ExposureSource.DEFAULT,
                "Could not determine who can read the repository; assuming internal.",
            )

    def _notify(self, record: ScanRecord) -> None:
        # Webhooks (#150) learn about the scan only after it is recorded, and their
        # problems never change its outcome.
        try:
            with span("scan.notify"):
                self._notifier.scan_finished(record)
        except Exception as exc:  # noqa: BLE001
            logger.error("Scan notifier failed for %s (%s)", record.job.id, type(exc).__name__)

    @staticmethod
    def _record_metrics(record: ScanRecord) -> None:
        execution = record.execution
        ended = execution.completed_at or execution.failed_at or execution.cancelled_at
        duration = (
            (ended - execution.started_at).total_seconds()
            if ended is not None and execution.started_at is not None
            else None
        )
        record_scan(execution.status.value, duration)

    def _was_cancelled(self, scan_id: UUID) -> bool:
        return self.get_scan(scan_id).execution.status is ScanExecutionStatus.CANCELLED

    def _transition(
        self,
        record: ScanRecord,
        status: ScanExecutionStatus,
        **changes: Any,
    ) -> ScanRecord | None:
        """Move ``record`` to ``status`` unless another writer changed it first.

        Returns the updated record, or ``None`` when the stored scan is no longer in
        the status ``record`` was read in (for example it was cancelled meanwhile).
        """
        updated = ScanRecord(
            job=record.job.model_copy(update={"status": status}),
            execution=ScanExecution.model_validate(
                {**record.execution.model_dump(), **changes, "status": status}
            ),
        )
        if not self._store.save_if_status(updated, record.execution.status):
            return None
        return updated
