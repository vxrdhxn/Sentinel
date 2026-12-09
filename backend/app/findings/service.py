"""Application service for reading findings and changing their state.

HTTP router -> FindingService -> FindingRepository / FindingEventRepository -> DB

Keeps the API layer free of repository and database details and converts
database failures into controlled application errors. Every change (status,
owner, remediation note) is recorded as an audit event in the same transaction
as the change itself. Status changes are validated by ``FindingLifecycle``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.findings.lifecycle import FindingLifecycle, InvalidFindingTransitionError
from backend.app.findings.trends import (
    OPEN_STATUSES,
    StatusTransition,
    TrendDay,
    compute_trends,
    window_start,
)
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import SYSTEM_ACTOR, FindingEvent, FindingEventType
from backend.app.repositories.finding_event_repository import FindingEventRepository
from backend.app.repositories.finding_repository import FindingRepository
from backend.app.scanners.models import Liveness

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FindingFilters:
    severity: Severity | None = None
    status: FindingStatus | None = None
    source: FindingSource | None = None
    repository: str | None = None
    owner: str | None = None
    liveness: Liveness | None = None
    query: str | None = None


@dataclass(frozen=True)
class FindingPage:
    items: list[Finding]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class FindingSummary:
    total: int
    by_severity: dict[Severity, int]
    by_status: dict[FindingStatus, int]
    by_target: list[tuple[str, int]]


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
                owner=filters.owner,
                liveness=filters.liveness,
                query=filters.query,
                limit=limit,
                offset=offset,
            )
        except SQLAlchemyError as exc:
            logger.error("Listing findings failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        return FindingPage(items=items, total=total, limit=limit, offset=offset)

    def get_summary(self, target_id: str | None = None) -> FindingSummary:
        try:
            total, severity_rows, status_rows, target_rows = self._repository.summary(target_id)
        except SQLAlchemyError as exc:
            logger.error("Summarizing findings failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None

        by_severity = {severity: 0 for severity in Severity}
        by_status = {status: 0 for status in FindingStatus}

        by_severity.update(dict(severity_rows))
        by_status.update(dict(status_rows))

        return FindingSummary(
            total=total,
            by_severity=by_severity,
            by_status=by_status,
            by_target=[(target, count) for target, count in target_rows if target is not None],
        )

    def get_trends(
        self, days: int, target_id: str | None = None, *, today: date | None = None
    ) -> list[TrendDay]:
        """Daily finding counts for the last ``days`` days, oldest first (#146)."""
        today = today or datetime.now(UTC).date()
        try:
            open_now, created, transitions = self._repository.trend_data(
                window_start(days, today), sorted(OPEN_STATUSES), target_id
            )
        except SQLAlchemyError as exc:
            logger.error("Computing finding trends failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        return compute_trends(
            days=days,
            today=today,
            open_now=open_now,
            created=created,
            transitions=[StatusTransition(at, before, after) for at, before, after in transitions],
        )

    def get_finding(self, finding_id: UUID) -> Finding:
        try:
            finding = self._repository.get_by_id(finding_id)
        except SQLAlchemyError as exc:
            logger.error("Retrieving finding failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        if finding is None:
            raise FindingNotFoundError(str(finding_id))
        return finding

    def list_related(self, finding_id: UUID, limit: int = 50) -> tuple[list[Finding], int]:
        """Other findings of the same secret value (context analysis), newest first.

        Returns up to ``limit`` of them and how many there are in all.
        """
        finding = self.get_finding(finding_id)
        if finding.value_fingerprint is None:
            return [], 0
        query = select(Finding).where(
            Finding.value_fingerprint == finding.value_fingerprint, Finding.id != finding.id
        )
        try:
            related = list(
                self._session.scalars(
                    query.order_by(Finding.created_at.desc(), Finding.id).limit(limit)
                )
            )
            total = len(related)
            if total == limit:
                total = len(list(self._session.scalars(query.with_only_columns(Finding.id))))
        except SQLAlchemyError as exc:
            logger.error("Retrieving related findings failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
        return related, total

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
            previous_verification = finding.verification_status
            finding.status = transition.new_status
            # Verification describes what scans found since the last human decision (#98).
            finding.verification_status = None
            finding.verification_scan_id = None
            finding.verification_updated_at = None
            self._events.add(
                FindingEvent(
                    finding_id=finding.id,
                    event_type=FindingEventType.STATUS_CHANGED,
                    from_status=transition.previous_status,
                    to_status=transition.new_status,
                    from_verification=previous_verification,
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

    def change_owner(
        self,
        finding_id: UUID,
        owner: str | None,
        *,
        actor: str = SYSTEM_ACTOR,
    ) -> Finding:
        """Set or clear (``None``) a finding's owner and record the change.

        Setting the owner it already has is a no-op: nothing is written and no
        event is recorded.

        Raises ``FindingNotFoundError`` or ``FindingServiceError``.
        """
        try:
            finding = self._repository.get_for_update(finding_id)
            if finding is None:
                raise FindingNotFoundError(str(finding_id))

            previous = finding.owner
            if previous == owner:
                self._session.rollback()  # release the row lock
                return finding

            finding.owner = owner
            self._events.add(
                FindingEvent(
                    finding_id=finding.id,
                    event_type=FindingEventType.OWNER_CHANGED,
                    from_owner=previous,
                    to_owner=owner,
                    actor=actor,
                )
            )
            self._session.commit()
        except FindingNotFoundError:
            self._session.rollback()
            raise
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.error("Changing finding owner failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None

        logger.info("Finding %s owner changed by %s", finding_id, actor)
        return finding

    def add_note(
        self,
        finding_id: UUID,
        note: str,
        *,
        actor: str = SYSTEM_ACTOR,
    ) -> FindingEvent:
        """Attach a remediation note to a finding as a ``note_added`` event.

        Raises ``FindingNotFoundError`` or ``FindingServiceError``.
        """
        try:
            if self._repository.get_by_id(finding_id) is None:
                raise FindingNotFoundError(str(finding_id))
            event = self._events.add(
                FindingEvent(
                    finding_id=finding_id,
                    event_type=FindingEventType.NOTE_ADDED,
                    actor=actor,
                    comment=note,
                )
            )
            self._session.commit()
        except FindingNotFoundError:
            self._session.rollback()
            raise
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.error("Adding finding note failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None

        logger.info("Note added to finding %s by %s", finding_id, actor)
        return event

    def list_events(self, finding_id: UUID) -> list[FindingEvent]:
        """Return a finding's audit events, newest first."""
        try:
            if self._repository.get_by_id(finding_id) is None:
                raise FindingNotFoundError(str(finding_id))
            return self._events.list_for_finding(finding_id)
        except SQLAlchemyError as exc:
            logger.error("Listing finding events failed (%s)", type(exc).__name__)
            raise FindingServiceError("findings are unavailable") from None
