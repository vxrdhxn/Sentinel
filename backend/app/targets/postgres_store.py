from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.finding import Finding
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.models.scan import ScanExecutionRecord, ScanJobRecord
from backend.app.scans.models import ScanExecutionStatus
from backend.app.targets.models import RepositoryTarget
from backend.app.targets.store import (
    TargetAlreadyExistsError,
    TargetInUseError,
    TargetNotFoundError,
)

_UNFINISHED_SCAN_STATUSES = (ScanExecutionStatus.PENDING.value, ScanExecutionStatus.RUNNING.value)


class PostgresTargetStore:
    """PostgreSQL-backed repository target store for the session's workspace."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, target: RepositoryTarget) -> None:
        record = RepositoryTargetRecord(
            id=target.id,
            provider=target.provider.value,
            url=target.url,
            default_branch=target.default_branch,
        )

        self.db.add(record)

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()

            if self._record(target.id) is not None:
                raise TargetAlreadyExistsError(target.id) from None

            raise

    def update(self, target: RepositoryTarget) -> None:
        record = self._record(target.id)
        if record is None:
            raise TargetNotFoundError(target.id)
        record.provider = target.provider.value
        record.url = target.url
        record.default_branch = target.default_branch
        self.db.commit()

    def delete(self, target_id: str) -> None:
        """Delete a target and its scans in one transaction; findings are kept.

        The target row is locked first. Starting a scan inserts a scan job that
        references the target, which waits on that lock, so no scan can start while
        the target is being deleted.
        """
        try:
            record = self.db.scalars(
                select(RepositoryTargetRecord)
                .where(RepositoryTargetRecord.id == target_id)
                .with_for_update()
            ).first()
            if record is None:
                raise TargetNotFoundError(target_id)

            scan_ids = select(ScanJobRecord.id).where(ScanJobRecord.target_id == target_id)
            unfinished = self.db.scalar(
                select(ScanJobRecord.id)
                .where(
                    ScanJobRecord.target_id == target_id,
                    ScanJobRecord.status.in_(_UNFINISHED_SCAN_STATUSES),
                )
                .limit(1)
            )
            if unfinished is not None:
                raise TargetInUseError(target_id)

            # Findings and their audit trail outlive the target: detach them.
            self.db.execute(
                update(Finding).where(Finding.target_id == target_id).values(target_id=None)
            )
            self.db.execute(
                update(Finding).where(Finding.last_scan_id.in_(scan_ids)).values(last_scan_id=None)
            )
            self.db.execute(
                update(Finding)
                .where(Finding.verification_scan_id.in_(scan_ids))
                .values(verification_scan_id=None)
            )
            self.db.execute(
                delete(ScanExecutionRecord).where(ScanExecutionRecord.scan_id.in_(scan_ids))
            )
            self.db.execute(delete(ScanJobRecord).where(ScanJobRecord.target_id == target_id))
            self.db.delete(record)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def get(self, target_id: str) -> RepositoryTarget | None:
        record = self._record(target_id)

        if record is None:
            return None

        return self._to_domain(record)

    def list(self) -> list[RepositoryTarget]:
        statement = select(RepositoryTargetRecord).order_by(RepositoryTargetRecord.id)
        records = self.db.scalars(statement).all()

        return [self._to_domain(record) for record in records]

    def _record(self, target_id: str) -> RepositoryTargetRecord | None:
        # Ids are unique inside the session's workspace, which the query is limited to.
        return self.db.scalar(
            select(RepositoryTargetRecord).where(RepositoryTargetRecord.id == target_id)
        )

    @staticmethod
    def _to_domain(record: RepositoryTargetRecord) -> RepositoryTarget:
        return RepositoryTarget(
            id=record.id,
            provider=record.provider,
            url=record.url,
            default_branch=record.default_branch,
        )
