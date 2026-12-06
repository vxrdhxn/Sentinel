"""Storage for scan jobs and their executions.

The service and the API work against the ``ScanStore`` protocol. The application uses
``PostgresScanStore`` (``backend.app.scans.postgres_store``); ``InMemoryScanStore`` is
kept for tests that do not need a database.
"""

from __future__ import annotations

import threading
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob


class ScanStoreError(Exception):
    """Raised when scans cannot be read or written. The message holds no internal detail."""


class ScanRecord(BaseModel):
    """A scan job together with its current execution."""

    model_config = ConfigDict(frozen=True)

    job: ScanJob
    execution: ScanExecution


class ScanStore(Protocol):
    def save(self, record: ScanRecord) -> None: ...

    def save_if_status(self, record: ScanRecord, expected: ScanExecutionStatus) -> bool:
        """Save ``record`` only if the stored scan is still in ``expected`` status.

        Returns whether the record was saved. Lets a cancellation and the background
        run race safely: whichever moves the scan out of a status first wins.
        """
        ...

    def get(self, scan_id: UUID) -> ScanRecord | None: ...

    def list(
        self,
        *,
        target_id: str | None = None,
        status: ScanExecutionStatus | None = None,
        limit: int,
        offset: int = 0,
    ) -> tuple[list[ScanRecord], int]:
        """Return one page of matching scans, newest first, and the total match count."""
        ...


class InMemoryScanStore:
    """Thread-safe in-process store. State is lost when the process restarts."""

    def __init__(self) -> None:
        self._records: dict[UUID, ScanRecord] = {}
        self._lock = threading.Lock()

    def save(self, record: ScanRecord) -> None:
        stored = record.model_copy(deep=True)
        with self._lock:
            self._records[stored.job.id] = stored

    def save_if_status(self, record: ScanRecord, expected: ScanExecutionStatus) -> bool:
        stored = record.model_copy(deep=True)
        with self._lock:
            current = self._records.get(stored.job.id)
            if current is None or current.execution.status != expected:
                return False
            self._records[stored.job.id] = stored
            return True

    def get(self, scan_id: UUID) -> ScanRecord | None:
        with self._lock:
            record = self._records.get(scan_id)
        return record.model_copy(deep=True) if record is not None else None

    def list(
        self,
        *,
        target_id: str | None = None,
        status: ScanExecutionStatus | None = None,
        limit: int,
        offset: int = 0,
    ) -> tuple[list[ScanRecord], int]:
        with self._lock:
            # Reversed insertion order breaks created_at ties in favour of the later scan.
            records = list(reversed(self._records.values()))
        matches = [
            record
            for record in records
            if (target_id is None or record.job.target_id == target_id)
            and (status is None or record.execution.status == status)
        ]
        matches.sort(key=lambda record: record.job.created_at, reverse=True)
        page = matches[offset : offset + limit]
        return [record.model_copy(deep=True) for record in page], len(matches)
