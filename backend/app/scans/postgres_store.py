"""PostgreSQL-backed ``ScanStore``.

Each call opens its own short-lived session from ``session_factory``, which must limit it to
one workspace (``workspace_sessions``) for everything but ``fail_interrupted``. Scans are saved
from FastAPI background tasks, which run after the request's own session has closed,
so the store cannot share a request-scoped session.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models.scan import ScanExecutionRecord, ScanJobRecord
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.store import ScanRecord, ScanStoreError
from backend.app.workspaces.scope import ALL_WORKSPACES

logger = logging.getLogger(__name__)

INTERRUPTED_ERROR = "scan interrupted by application restart"
_UNFINISHED = (ScanExecutionStatus.PENDING.value, ScanExecutionStatus.RUNNING.value)


class PostgresScanStore:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def save(self, record: ScanRecord) -> None:
        try:
            with self._session_factory() as session:
                row = session.get(ScanJobRecord, record.job.id)
                if row is None:
                    row = ScanJobRecord(id=record.job.id)
                    row.execution = ScanExecutionRecord(id=record.execution.id)
                    session.add(row)
                _apply(row, record)
                session.commit()
        except SQLAlchemyError as exc:
            raise _store_error("save", exc) from None

    def save_if_status(self, record: ScanRecord, expected: ScanExecutionStatus) -> bool:
        try:
            with self._session_factory() as session:
                # Lock only the job row: the joined execution is an outer join,
                # which PostgreSQL cannot lock.
                row = session.scalars(
                    select(ScanJobRecord)
                    .where(ScanJobRecord.id == record.job.id)
                    .with_for_update(of=ScanJobRecord)
                ).first()
                if row is None or row.status != expected.value:
                    session.rollback()
                    return False
                _apply(row, record)
                session.commit()
                return True
        except SQLAlchemyError as exc:
            raise _store_error("save", exc) from None

    def get(self, scan_id: UUID) -> ScanRecord | None:
        try:
            with self._session_factory() as session:
                row = session.get(ScanJobRecord, scan_id)
                return _to_domain(row) if row is not None else None
        except SQLAlchemyError as exc:
            raise _store_error("read", exc) from None

    def list(
        self,
        *,
        target_id: str | None = None,
        status: ScanExecutionStatus | None = None,
        limit: int,
        offset: int = 0,
    ) -> tuple[list[ScanRecord], int]:
        conditions = []
        if target_id is not None:
            conditions.append(ScanJobRecord.target_id == target_id)
        if status is not None:
            conditions.append(ScanJobRecord.status == status.value)

        page = (
            select(ScanJobRecord)
            .where(*conditions)
            .order_by(ScanJobRecord.created_at.desc(), ScanJobRecord.id.desc())
            .limit(limit)
            .offset(offset)
        )
        count = select(func.count()).select_from(ScanJobRecord).where(*conditions)
        try:
            with self._session_factory() as session:
                rows = session.scalars(page).unique().all()
                total = session.scalar(count) or 0
                return [_to_domain(row) for row in rows], total
        except SQLAlchemyError as exc:
            raise _store_error("read", exc) from None

    def fail_interrupted(self, now: datetime | None = None) -> int:
        """Mark scans of every workspace left pending or running by a previous process as failed.

        Scans run as in-process background tasks, so after a restart nothing will ever
        finish them. Returns the number of scans updated. Assumes a single application
        process: another live worker's running scans would be failed too.
        """
        now = now or datetime.now(UTC)
        try:
            with self._session_factory() as session:
                scan_ids = list(
                    session.scalars(
                        select(ScanJobRecord.id)
                        .where(ScanJobRecord.status.in_(_UNFINISHED))
                        .with_for_update()
                        .execution_options(**ALL_WORKSPACES)
                    )
                )
                if scan_ids:
                    failed = ScanExecutionStatus.FAILED.value
                    session.execute(
                        update(ScanJobRecord)
                        .where(ScanJobRecord.id.in_(scan_ids))
                        .values(status=failed)
                        .execution_options(**ALL_WORKSPACES)
                    )
                    session.execute(
                        update(ScanExecutionRecord)
                        .where(ScanExecutionRecord.scan_id.in_(scan_ids))
                        .values(status=failed, failed_at=now, error=INTERRUPTED_ERROR)
                        .execution_options(**ALL_WORKSPACES)
                    )
                session.commit()
                return len(scan_ids)
        except SQLAlchemyError as exc:
            raise _store_error("recover", exc) from None


def _apply(row: ScanJobRecord, record: ScanRecord) -> None:
    job, execution = record.job, record.execution
    row.target_id = job.target_id
    row.status = job.status.value
    row.created_at = job.created_at

    stored = row.execution
    stored.id = execution.id
    stored.status = execution.status.value
    stored.started_at = execution.started_at
    stored.completed_at = execution.completed_at
    stored.failed_at = execution.failed_at
    stored.cancelled_at = execution.cancelled_at
    stored.finding_count = execution.finding_count
    stored.error = execution.error
    stored.exposure = execution.exposure
    stored.exposure_source = execution.exposure_source
    stored.exposure_reason = execution.exposure_reason


def _to_domain(row: ScanJobRecord) -> ScanRecord:
    execution = row.execution
    return ScanRecord(
        job=ScanJob(
            id=row.id,
            target_id=row.target_id,
            status=ScanExecutionStatus(row.status),
            created_at=_aware(row.created_at),
        ),
        execution=ScanExecution(
            id=execution.id,
            scan_id=row.id,
            status=ScanExecutionStatus(execution.status),
            started_at=_aware(execution.started_at),
            completed_at=_aware(execution.completed_at),
            failed_at=_aware(execution.failed_at),
            cancelled_at=_aware(execution.cancelled_at),
            finding_count=execution.finding_count,
            error=execution.error,
            exposure=execution.exposure,
            exposure_source=execution.exposure_source,
            exposure_reason=execution.exposure_reason,
        ),
    )


def _aware(value: datetime | None) -> datetime | None:
    # PostgreSQL returns aware timestamps; SQLite (used by some tests) drops the zone.
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _store_error(action: str, exc: SQLAlchemyError) -> ScanStoreError:
    logger.error("Scan store %s failed (%s)", action, type(exc).__name__)
    return ScanStoreError(f"failed to {action} scans")
