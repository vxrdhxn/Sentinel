"""PostgreSQL storage for custom detection rules (#136)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.detection_rule import DetectionRuleRecord
from backend.app.rules.models import DetectionRule


class RuleAlreadyExistsError(Exception):
    pass


class RuleNotFoundError(Exception):
    pass


class RuleStore:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, *, enabled_only: bool = False) -> list[DetectionRule]:
        statement = select(DetectionRuleRecord).order_by(DetectionRuleRecord.id)
        if enabled_only:
            statement = statement.where(DetectionRuleRecord.enabled.is_(True))
        return [_to_domain(row) for row in self.db.scalars(statement)]

    def _row(self, rule_id: str) -> DetectionRuleRecord | None:
        # Ids are unique inside the session's workspace, which the query is limited to.
        return self.db.scalar(select(DetectionRuleRecord).where(DetectionRuleRecord.id == rule_id))

    def get(self, rule_id: str) -> DetectionRule | None:
        row = self._row(rule_id)
        return _to_domain(row) if row is not None else None

    def add(self, rule: DetectionRule) -> DetectionRule:
        row = DetectionRuleRecord(id=rule.id)
        _apply(row, rule)
        self.db.add(row)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise RuleAlreadyExistsError(rule.id) from None
        self.db.refresh(row)
        return _to_domain(row)

    def update(self, rule: DetectionRule) -> DetectionRule:
        row = self._row(rule.id)
        if row is None:
            raise RuleNotFoundError(rule.id)
        _apply(row, rule)
        self.db.commit()
        self.db.refresh(row)
        return _to_domain(row)

    def delete(self, rule_id: str) -> None:
        row = self._row(rule_id)
        if row is None:
            raise RuleNotFoundError(rule_id)
        self.db.delete(row)
        self.db.commit()


def _apply(row: DetectionRuleRecord, rule: DetectionRule) -> None:
    row.description = rule.description
    row.regex = rule.regex
    row.keywords = ",".join(rule.keywords)
    row.entropy = rule.entropy
    row.enabled = rule.enabled


def _to_domain(row: DetectionRuleRecord) -> DetectionRule:
    return DetectionRule(
        id=row.id,
        description=row.description,
        regex=row.regex,
        keywords=[item for item in row.keywords.split(",") if item],
        entropy=row.entropy,
        enabled=row.enabled,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
