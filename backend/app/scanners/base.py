from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend.app.scanners.models import ScanInput, ScanResult


class ScannerError(Exception):
    """A scan failure whose message is safe to show: it holds no secrets, paths or output."""


@runtime_checkable
class Scanner(Protocol):
    """Common interface all secret discovery scanners must implement.

    A scanner may also have a boolean ``incomplete`` attribute, true after a scan that could
    not read everything: findings missing from its results are then not taken for fixed.
    """

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        """Perform discovery on the given input and return normalized results."""
        ...
