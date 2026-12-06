"""Storage for repository scan targets.

The API works against the ``TargetStore`` protocol. The application uses
``PostgresTargetStore`` (``backend.app.targets.postgres_store``); ``InMemoryTargetStore``
is kept for tests that do not need a database.
"""

from __future__ import annotations

import threading
from typing import Protocol

from backend.app.targets.models import RepositoryTarget


class TargetAlreadyExistsError(Exception):
    """Raised when a target ID is already registered."""


class TargetNotFoundError(Exception):
    """Raised when a target ID does not refer to a registered target."""


class TargetInUseError(Exception):
    """Raised when a target cannot be deleted because a scan of it has not finished."""


class TargetStore(Protocol):
    def add(self, target: RepositoryTarget) -> None: ...

    def update(self, target: RepositoryTarget) -> None:
        """Replace the stored target with the same ID. Raises ``TargetNotFoundError``."""
        ...

    def delete(self, target_id: str) -> None:
        """Remove a target and its scan history; its findings are kept, detached.

        Raises ``TargetNotFoundError`` or ``TargetInUseError``.
        """
        ...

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

    def update(self, target: RepositoryTarget) -> None:
        with self._lock:
            if target.id not in self._targets:
                raise TargetNotFoundError(target.id)
            self._targets[target.id] = target

    def delete(self, target_id: str) -> None:
        # Holds no scans or findings, so there is nothing to detach or check.
        with self._lock:
            if self._targets.pop(target_id, None) is None:
                raise TargetNotFoundError(target_id)

    def get(self, target_id: str) -> RepositoryTarget | None:
        with self._lock:
            return self._targets.get(target_id)

    def list(self) -> list[RepositoryTarget]:
        with self._lock:
            return [self._targets[key] for key in sorted(self._targets)]
