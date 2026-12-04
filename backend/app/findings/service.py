"""Application service for reading findings and changing their status.

HTTP router -> FindingService -> FindingRepository / FindingEventRepository -> DB

Keeps the API layer free of repository and database details and converts
database failures into controlled application errors. Status changes are
validated by ``FindingLifecycle`` and recorded as audit events in the same
transaction as the status update.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.findings.lifecycle import FindingLifecycle, InvalidFindingTransitionError
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import SYSTEM_ACTOR, FindingEvent, FindingEventType
from backend.app.repositories.finding_event_repository import FindingEventRepository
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
    def __init__(self, session: Session, lifecycle: FindingLifecycle | None = None) -> None:
        self._session = session
        self._repository = FindingRepository(session)
        self._events = FindingEventRepository(session)
        self._lifecycle = lifecycle or FindingLifecycle()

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

    def change_status(
        self,
        finding_id: UUID,
        new_status: FindingStatus,
        *,
        comment: str | None = None,
        actor: str = SYSTEM_ACTOR,
    ) -> Finding:
        """Move a finding to ``new_status`` and record the change as an event.

        The status update and the audit event are committed together. On any
        failure the transaction is rolled back, so nothing changes.

        Raises ``FindingNotFoundError``, ``InvalidFindingTransitionError``
        (including a change to the current status) or ``FindingServiceError``.
        """
        try:
            finding = self._repository.get_for_update(finding_id)
            if finding is None:
                raise FindingNotFoundError(str(finding_id))

            transition = self._lifecycle.transition(finding.status, new_status)
            finding.status = transition.new_status
            self._events.add(
                FindingEvent(
                    finding_id=finding.id,
                    event_type=FindingEventType.STATUS_CHANGED,
                    from_status=transition.previous_status,
                    to_status=transition.new_status,
                    actor=actor,
                    comment=comment,
                )
            )
            self._session.commit()
        except (FindingNotFoundError, InvalidFindingTransitionError):
            self._session.rollback()
            raise
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.error("Changing finding status failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None

        logger.info(
            "Finding %s status changed %s -> %s by %s",
            finding_id,
            transition.previous_status.value,
            transition.new_status.value,
            actor,
        )
        return finding

    def list_events(self, finding_id: UUID) -> list[FindingEvent]:
        """Return a finding's audit events, oldest first."""
        try:
            if self._repository.get_by_id(finding_id) is None:
                raise FindingNotFoundError(str(finding_id))
            return self._events.list_for_finding(finding_id)
        except SQLAlchemyError as exc:
            logger.error("Listing finding events failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
