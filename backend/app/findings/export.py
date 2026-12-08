"""Findings as a CSV report (#148).

Rows never contain secret values: findings only reference a secret by type. Text that
comes from scanned repositories (names, paths, owners) is neutralized so spreadsheet
programs show it instead of running it as a formula (CSV injection).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from backend.app.findings.service import FindingFilters, FindingService
from backend.app.models.finding import Finding

PAGE_SIZE = 500
MAX_ROWS = 100_000
"""Upper bound on one export, to keep memory bounded; the response says if it was cut."""

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: object) -> str:
    """The value as CSV text, prefixed with ``'`` if a spreadsheet would treat it as a formula."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


def _secret_type(finding: Finding) -> object:
    return finding.secret.secret_type if finding.secret is not None else None


COLUMNS: list[tuple[str, Callable[[Finding], object]]] = [
    ("id", lambda f: f.id),
    ("severity", lambda f: f.severity),
    ("status", lambda f: f.status),
    ("risk_score", lambda f: f.risk_score),
    ("confidence", lambda f: f.confidence),
    ("secret_type", _secret_type),
    ("source", lambda f: f.source),
    ("repository", lambda f: f.repository),
    ("file_path", lambda f: f.file_path),
    ("line_number", lambda f: f.line_number),
    ("owner", lambda f: f.owner),
    ("verification_status", lambda f: f.verification_status),
    ("liveness", lambda f: f.liveness),
    ("created_at", lambda f: f.created_at),
    ("updated_at", lambda f: f.updated_at),
]


def _value(value: object) -> object:
    # Enum members (StrEnum) are written as their value, not "Severity.HIGH".
    return getattr(value, "value", value)


@dataclass(frozen=True)
class FindingsExport:
    csv: str
    rows: int
    """Findings written."""
    matched: int
    """Findings matching the filters; more than ``rows`` if the export was capped."""


def export_findings_csv(
    service: FindingService, filters: FindingFilters, *, max_rows: int = MAX_ROWS
) -> FindingsExport:
    """Every finding matching ``filters`` as CSV, newest first, at most ``max_rows``."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([name for name, _ in COLUMNS])

    rows = 0
    matched = 0
    while rows < max_rows:
        page = service.list_findings(filters, limit=min(PAGE_SIZE, max_rows - rows), offset=rows)
        matched = page.total
        for finding in page.items:
            writer.writerow([safe_cell(_value(get(finding))) for _, get in COLUMNS])
        rows += len(page.items)
        if not page.items or rows >= page.total:
            break
    return FindingsExport(csv=buffer.getvalue(), rows=rows, matched=max(matched, rows))
