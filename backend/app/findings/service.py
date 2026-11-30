"""Application service for reading persisted findings.

HTTP router -> FindingService -> FindingRepository -> DB

Keeps the API layer free of repository and database details and converts
database failures into controlled application errors.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.repositories.finding_repository import FindingRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FindingFilters:
    severity: Severity | None = None
    status: FindingStatus | None = None
    source: FindingSource | None = None
    repository: str | None = None


@dataclass(frozen=True)
class FindingPage:
    items: list[Finding]
    total: int
    limit: int
    offset: int


class FindingNotFoundError(Exception):
    """Raised when a requested finding does not exist."""


class FindingServiceError(Exception):
    """Raised when findings cannot be retrieved. Carries no database details."""


class FindingService:
    def __init__(self, session: Session) -> None:
        self._repository = FindingRepository(session)

    def list_findings(
        self,
        filters: FindingFilters | None = None,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> FindingPage:
        filters = filters or FindingFilters()
        try:
            items, total = self._repository.list_filtered(
                severity=filters.severity,
                status=filters.status,
                source=filters.source,
                repository=filters.repository,
                limit=limit,
                offset=offset,
            )
        except SQLAlchemyError as exc:
            logger.error("Listing findings failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        return FindingPage(items=items, total=total, limit=limit, offset=offset)

    def get_finding(self, finding_id: UUID) -> Finding:
        try:
            finding = self._repository.get_by_id(finding_id)
        except SQLAlchemyError as exc:
            logger.error("Retrieving finding failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        if finding is None:
            raise FindingNotFoundError(str(finding_id))
        return finding
