from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.finding_event import FindingEvent
from backend.app.repositories.base import BaseRepository


class FindingEventRepository(BaseRepository[FindingEvent]):
    model = FindingEvent

    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def list_for_finding(self, finding_id: UUID) -> list[FindingEvent]:
        """Return a finding's events, newest first."""
        stmt = (
            select(FindingEvent)
            .where(FindingEvent.finding_id == finding_id)
            .order_by(FindingEvent.created_at.desc(), FindingEvent.id.desc())
        )
        return list(self.session.execute(stmt).scalars().all())
