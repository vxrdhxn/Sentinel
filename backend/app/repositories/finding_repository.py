from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import FindingEvent
from backend.app.models.secret import Secret
from backend.app.repositories.base import BaseRepository
from backend.app.scanners.models import Liveness

LIKE_ESCAPE = "\\"


def _text_search(query: str) -> ColumnElement[bool]:
    """Case-insensitive substring match over the searchable finding fields."""
    escaped = "".join(LIKE_ESCAPE + ch if ch in (LIKE_ESCAPE, "%", "_") else ch for ch in query)
    pattern = f"%{escaped}%"
    secret_types = select(Secret.id).where(Secret.secret_type.ilike(pattern, escape=LIKE_ESCAPE))
    return or_(
        Finding.repository.ilike(pattern, escape=LIKE_ESCAPE),
        Finding.file_path.ilike(pattern, escape=LIKE_ESCAPE),
        Finding.owner.ilike(pattern, escape=LIKE_ESCAPE),
        Finding.secret_id.in_(secret_types),
    )


class FindingRepository(BaseRepository[Finding]):
    model = Finding

    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_for_update(self, finding_id: UUID) -> Finding | None:
        """Load a finding and lock its row until the transaction ends.

        Serializes concurrent changes to the same finding, so two requests
        cannot both validate a transition against the same old status.
        """
        stmt = (
            select(Finding)
            .where(Finding.id == finding_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_by_secret(self, secret_id: UUID) -> list[Finding]:
        stmt = select(Finding).where(Finding.secret_id == secret_id)
        return list(self.session.execute(stmt).scalars().all())

    def list_by_target_for_update(self, target_id: str) -> list[Finding]:
        """Load a target's findings, locking their rows until the transaction ends."""
        stmt = (
            select(Finding)
            .where(Finding.target_id == target_id)
            .order_by(Finding.id)  # one lock order, so concurrent scans cannot deadlock
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list(self.session.execute(stmt).scalars().all())

    def list_by_status(self, status: FindingStatus) -> list[Finding]:
        stmt = select(Finding).where(Finding.status == status)
        return list(self.session.execute(stmt).scalars().all())

    def list_filtered(
        self,
        *,
        severity: Severity | None = None,
        status: FindingStatus | None = None,
        source: FindingSource | None = None,
        repository: str | None = None,
        owner: str | None = None,
        liveness: Liveness | None = None,
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Finding], int]:
        """List findings with optional filters and pagination.

        ``query`` is a case-insensitive substring matched against the repository, file
        path, owner and secret type; ``%`` and ``_`` in it match literally.

        Returns (items, total_count); total_count reflects the filtered
        count before pagination is applied, for building paginated responses.
        """
        stmt = select(Finding)
        count_stmt = select(func.count()).select_from(Finding)

        if severity is not None:
            stmt = stmt.where(Finding.severity == severity)
            count_stmt = count_stmt.where(Finding.severity == severity)
        if status is not None:
            stmt = stmt.where(Finding.status == status)
            count_stmt = count_stmt.where(Finding.status == status)
        if source is not None:
            stmt = stmt.where(Finding.source == source)
            count_stmt = count_stmt.where(Finding.source == source)
        if repository is not None:
            stmt = stmt.where(Finding.repository == repository)
            count_stmt = count_stmt.where(Finding.repository == repository)
        if owner is not None:
            stmt = stmt.where(Finding.owner == owner)
            count_stmt = count_stmt.where(Finding.owner == owner)
        if liveness is not None:
            stmt = stmt.where(Finding.liveness == liveness)
            count_stmt = count_stmt.where(Finding.liveness == liveness)
        if query:
            condition = _text_search(query)
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = self.session.execute(count_stmt).scalar_one()

        # The id breaks ties between findings from the same scan, so pages never overlap.
        stmt = (
            stmt.order_by(Finding.created_at.desc(), Finding.id.desc()).limit(limit).offset(offset)
        )
        items = list(self.session.execute(stmt).scalars().all())

        return items, total

    def summary(self, target_id: str | None = None):
        """Return database-aggregated finding counts."""
        total_stmt = select(func.count()).select_from(Finding)
        if target_id is not None:
            total_stmt = total_stmt.where(Finding.target_id == target_id)
        total = self.session.execute(total_stmt).scalar_one()

        severity_stmt = select(Finding.severity, func.count()).group_by(Finding.severity)
        status_stmt = select(Finding.status, func.count()).group_by(Finding.status)
        target_stmt = (
            select(Finding.target_id, func.count())
            .where(Finding.target_id.is_not(None))
            .group_by(Finding.target_id)
        )

        if target_id is not None:
            severity_stmt = severity_stmt.where(Finding.target_id == target_id)
            status_stmt = status_stmt.where(Finding.target_id == target_id)
            target_stmt = target_stmt.where(Finding.target_id == target_id)

        severity_counts = self.session.execute(severity_stmt).all()
        status_counts = self.session.execute(status_stmt).all()
        target_counts = self.session.execute(target_stmt).all()

        return total, severity_counts, status_counts, target_counts

    def trend_data(
        self, since: datetime, open_statuses: list[str], target_id: str | None = None
    ) -> tuple[int, list[datetime], list[tuple[datetime, str | None, str]]]:
        """Inputs for finding trends (#146): open count now, creation times and status
        transitions since ``since``. Only timestamps and statuses are loaded."""
        open_stmt = (
            select(func.count()).select_from(Finding).where(Finding.status.in_(open_statuses))
        )
        created_stmt = select(Finding.created_at).where(Finding.created_at >= since)
        events_stmt = select(
            FindingEvent.created_at, FindingEvent.from_status, FindingEvent.to_status
        ).where(FindingEvent.created_at >= since, FindingEvent.to_status.is_not(None))
        if target_id is not None:
            open_stmt = open_stmt.where(Finding.target_id == target_id)
            created_stmt = created_stmt.where(Finding.target_id == target_id)
            events_stmt = events_stmt.join(Finding, FindingEvent.finding_id == Finding.id).where(
                Finding.target_id == target_id
            )

        open_now = self.session.execute(open_stmt).scalar_one()
        created = list(self.session.scalars(created_stmt))
        transitions = [tuple(row) for row in self.session.execute(events_stmt)]
        return open_now, created, transitions  # type: ignore[return-value]
