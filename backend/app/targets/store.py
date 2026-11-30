"""Storage for repository scan targets.

Targets are not persisted to the database yet, so the API works against the
``TargetStore`` protocol. ``InMemoryTargetStore`` is the current implementation; a
database-backed store can replace it without changing the routes or the scan service.
"""

from __future__ import annotations

import threading
from typing import Protocol

from backend.app.targets.models import RepositoryTarget


class TargetAlreadyExistsError(Exception):
    """Raised when a target ID is already registered."""


class TargetStore(Protocol):
    def add(self, target: RepositoryTarget) -> None: ...

    def get(self, target_id: str) -> RepositoryTarget | None: ...

    def list(self) -> list[RepositoryTarget]: ...


class InMemoryTargetStore:
    """Thread-safe in-process store. State is lost when the process restarts."""

    def __init__(self) -> None:
        self._targets: dict[str, RepositoryTarget] = {}
        self._lock = threading.Lock()

    def add(self, target: RepositoryTarget) -> None:
        with self._lock:
            if target.id in self._targets:
                raise TargetAlreadyExistsError(target.id)
            self._targets[target.id] = target

    def get(self, target_id: str) -> RepositoryTarget | None:
        with self._lock:
            return self._targets.get(target_id)

    def list(self) -> list[RepositoryTarget]:
        with self._lock:
            return [self._targets[key] for key in sorted(self._targets)]
