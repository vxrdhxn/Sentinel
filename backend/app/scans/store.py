"""Storage for scan jobs and their executions.

Scan jobs are not persisted to the database yet, so the API works against the
``ScanStore`` protocol. ``InMemoryScanStore`` is the current implementation; a
database-backed store can replace it without changing the service or the routes.
"""

from __future__ import annotations

import threading
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.app.scans.models import ScanExecution, ScanJob


class ScanRecord(BaseModel):
    """A scan job together with its current execution."""

    model_config = ConfigDict(frozen=True)

    job: ScanJob
    execution: ScanExecution


class ScanStore(Protocol):
    def save(self, record: ScanRecord) -> None: ...

    def get(self, scan_id: UUID) -> ScanRecord | None: ...


class InMemoryScanStore:
    """Thread-safe in-process store. State is lost when the process restarts."""

    def __init__(self) -> None:
        self._records: dict[UUID, ScanRecord] = {}
        self._lock = threading.Lock()

    def save(self, record: ScanRecord) -> None:
        stored = record.model_copy(deep=True)
        with self._lock:
            self._records[stored.job.id] = stored

    def get(self, scan_id: UUID) -> ScanRecord | None:
        with self._lock:
            record = self._records.get(scan_id)
        return record.model_copy(deep=True) if record is not None else None
