"""From a Git platform event to a scan, and from the finished scan to a commit status."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import database
from backend.app.config import settings
from backend.app.integrations.events import PLATFORM_NAMES, Platform, PushEvent
from backend.app.integrations.statuses import CheckState, StatusReport, StatusReporter
from backend.app.models.finding import Finding, FindingStatus, Severity
from backend.app.models.platform_check import PlatformCheck
from backend.app.scans.configuration import DEFAULT_SCANNERS, ScanConfiguration, ScanOptions
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.service import ScanService, StartScanCommand
from backend.app.scans.store import ScanRecord
from backend.app.targets.models import RepositoryTarget
from backend.app.targets.urls import parse_repository

logger = logging.getLogger(__name__)

SEVERITY_ORDER = (Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL)
OPEN_STATUSES = (FindingStatus.DISCOVERED, FindingStatus.CONFIRMED)


def find_target(event: PushEvent, targets: Sequence[RepositoryTarget]) -> RepositoryTarget | None:
    """The registered remote target for the event's repository, if any (oldest id first)."""
    for target in sorted(targets, key=lambda item: item.id):
        if not target.is_local and parse_repository(target.url) == event.repository:
            return target
    return None


def severities_at_or_above(threshold: str) -> list[Severity]:
    index = SEVERITY_ORDER.index(Severity(threshold))
    return list(SEVERITY_ORDER[index:])


def scan_url(scan_id: UUID) -> str | None:
    base = settings.public_url.strip().rstrip("/")
    return f"{base}/scans/{scan_id}" if base else None


@dataclass(frozen=True)
class StartedCheck:
    record: ScanRecord
    command: StartScanCommand
    check_id: UUID


def start_check(
    event: PushEvent,
    target: RepositoryTarget,
    scans: ScanService,
    session: Session,
) -> StartedCheck:
    """Create the scan of the event's branch and remember the check. Does not run it.

    Raises the scan service's errors (invalid request, store unavailable) unchanged.
    """
    command = StartScanCommand(
        target=target,
        configuration=ScanConfiguration(
            target_id=target.id,
            scanners=DEFAULT_SCANNERS,
            options=ScanOptions(branch=event.branch),
        ),
    )
    record = scans.create_scan(command)
    check = PlatformCheck(
        scan_id=record.job.id,
        platform=event.platform.value,
        repository=event.repository.path,
        status_path=event.status_path,
        branch=event.branch,
        commit_sha=event.commit,
        pull_request=event.pull_request,
        state=CheckState.PENDING.value,
        description="Scanning for secrets…",
    )
    session.add(check)
    session.commit()
    logger.info(
        "%s event for %s started scan %s",
        PLATFORM_NAMES[event.platform],
        target.id,
        record.job.id,
    )
    return StartedCheck(record=record, command=command, check_id=check.id)


def _outcome(session: Session, record: ScanRecord) -> tuple[CheckState, str]:
    execution = record.execution
    if execution.status is not ScanExecutionStatus.COMPLETED:
        return CheckState.ERROR, f"Scan {execution.status.value}: {execution.error or 'no result'}"
    threshold = settings.platform_check_fail_on
    blocking = session.scalar(
        select(func.count())
        .select_from(Finding)
        .where(
            Finding.last_scan_id == record.job.id,
            Finding.status.in_([status.value for status in OPEN_STATUSES]),
            Finding.severity.in_([item.value for item in severities_at_or_above(threshold)]),
        )
    )
    if blocking:
        plural = "secret" if blocking == 1 else "secrets"
        return CheckState.FAILURE, f"{blocking} open {plural} of {threshold} severity or above"
    found = execution.finding_count
    if found:
        return (
            CheckState.SUCCESS,
            f"No open secrets of {threshold} severity or above ({found} lower)",
        )
    return CheckState.SUCCESS, "No secrets found"


class PlatformCheckReporter:
    """Reports check states to the platform and records them on the ``PlatformCheck``."""

    def __init__(
        self,
        session_factory: Callable[[], Session] | None = None,
        reporter: StatusReporter | None = None,
    ) -> None:
        self._session_factory = session_factory or (lambda: database.SessionLocal())
        self._reporter = reporter or StatusReporter()

    def report_pending(self, check_id: UUID) -> None:
        """Mark the commit as being scanned. Never raises."""
        try:
            with self._session_factory() as session:
                check = session.get(PlatformCheck, check_id)
                if check is not None and check.state == CheckState.PENDING.value:
                    self._send(check, CheckState.PENDING, check.description or "")
                    session.commit()
        except Exception as exc:  # noqa: BLE001 - reporting is best effort
            logger.error("Reporting a pending check failed (%s)", type(exc).__name__)

    def scan_finished(self, record: ScanRecord) -> None:
        """ScanNotifier: report the finished scan, if a platform event started it."""
        try:
            with self._session_factory() as session:
                check = session.scalar(
                    select(PlatformCheck).where(PlatformCheck.scan_id == record.job.id)
                )
                if check is None:
                    return
                state, description = _outcome(session, record)
                self._send(check, state, description)
                session.commit()
        except Exception as exc:  # noqa: BLE001 - reporting is best effort
            logger.error(
                "Reporting the check for scan %s failed (%s)", record.job.id, type(exc).__name__
            )

    def _send(self, check: PlatformCheck, state: CheckState, description: str) -> None:
        result = self._reporter.report(
            StatusReport(
                platform=Platform(check.platform),
                status_path=check.status_path,
                commit=check.commit_sha,
                state=state,
                description=description,
                target_url=scan_url(check.scan_id),
            )
        )
        check.state = state.value
        check.description = description[:140]
        check.reported_at = datetime.now(UTC) if result.ok else check.reported_at
        check.report_error = None if result.ok else (result.error or "failed")[:200]


class CompositeNotifier:
    """Tells several notifiers about a finished scan; one failing does not stop the rest."""

    def __init__(self, *notifiers: object) -> None:
        self._notifiers = notifiers

    def scan_finished(self, record: ScanRecord) -> None:
        for notifier in self._notifiers:
            try:
                notifier.scan_finished(record)  # type: ignore[attr-defined]
            except Exception as exc:  # noqa: BLE001
                logger.error("Scan notifier failed (%s)", type(exc).__name__)
