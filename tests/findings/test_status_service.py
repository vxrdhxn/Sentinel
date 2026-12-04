"""FindingService status transitions and audit events.

Uses an in-memory SQLite database, so no live PostgreSQL instance is required.
(SQLite ignores the row lock taken by ``get_for_update``; the locking itself is
exercised by the PostgreSQL-backed API tests.)
"""

from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.app.findings.lifecycle import InvalidFindingTransitionError
from backend.app.findings.service import (
    FindingNotFoundError,
    FindingService,
    FindingServiceError,
)
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import SYSTEM_ACTOR, FindingEvent, FindingEventType
from backend.app.models.secret import Secret, SecretType


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture
def service(session: Session) -> FindingService:
    return FindingService(session)


def add_finding(session: Session, status: FindingStatus = FindingStatus.DISCOVERED) -> Finding:
    secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{uuid4()}")
    session.add(secret)
    session.flush()
    finding = Finding(
        secret_id=secret.id,
        source=FindingSource.GIT,
        repository="org/repo",
        confidence=0.9,
        severity=Severity.HIGH,
        status=status,
    )
    session.add(finding)
    session.commit()
    return finding


def event_count(session: Session) -> int:
    return session.execute(select(func.count()).select_from(FindingEvent)).scalar_one()


def test_valid_transition_updates_status_and_records_event(session, service) -> None:
    finding = add_finding(session)

    updated = service.change_status(
        finding.id, FindingStatus.CONFIRMED, comment="Verified with the owning team"
    )

    assert updated.status == FindingStatus.CONFIRMED
    session.expire_all()
    assert session.get(Finding, finding.id).status == FindingStatus.CONFIRMED

    [event] = service.list_events(finding.id)
    assert event.finding_id == finding.id
    assert event.event_type == FindingEventType.STATUS_CHANGED
    assert event.from_status == FindingStatus.DISCOVERED
    assert event.to_status == FindingStatus.CONFIRMED
    assert event.actor == SYSTEM_ACTOR
    assert event.comment == "Verified with the owning team"
    assert event.created_at is not None


def test_comment_is_optional(session, service) -> None:
    finding = add_finding(session)

    service.change_status(finding.id, FindingStatus.REMEDIATED)

    [event] = service.list_events(finding.id)
    assert event.comment is None


def test_actor_can_be_supplied(session, service) -> None:
    finding = add_finding(session)

    service.change_status(finding.id, FindingStatus.CONFIRMED, actor="analyst@example.com")

    assert service.list_events(finding.id)[0].actor == "analyst@example.com"


@pytest.mark.parametrize(
    ("current", "requested"),
    [
        (FindingStatus.REMEDIATED, FindingStatus.CONFIRMED),
        (FindingStatus.FALSE_POSITIVE, FindingStatus.REMEDIATED),
        (FindingStatus.CONFIRMED, FindingStatus.DISCOVERED),
        (FindingStatus.DISCOVERED, FindingStatus.DISCOVERED),
    ],
)
def test_invalid_transition_raises_and_changes_nothing(
    session, service, current: FindingStatus, requested: FindingStatus
) -> None:
    finding = add_finding(session, status=current)

    with pytest.raises(InvalidFindingTransitionError) as exc_info:
        service.change_status(finding.id, requested)

    assert exc_info.value.current == current
    assert exc_info.value.requested == requested
    session.expire_all()
    assert session.get(Finding, finding.id).status == current
    assert event_count(session) == 0


def test_missing_finding_raises_not_found(session, service) -> None:
    with pytest.raises(FindingNotFoundError):
        service.change_status(uuid4(), FindingStatus.CONFIRMED)
    assert event_count(session) == 0


def test_every_transition_is_recorded_in_order(session, service) -> None:
    finding = add_finding(session)

    service.change_status(finding.id, FindingStatus.FALSE_POSITIVE, comment="Test fixture")
    service.change_status(finding.id, FindingStatus.CONFIRMED, comment="Actually real")
    service.change_status(finding.id, FindingStatus.REMEDIATED, comment="Key rotated")

    events = service.list_events(finding.id)  # newest first
    assert [(e.from_status, e.to_status) for e in events] == [
        (FindingStatus.CONFIRMED, FindingStatus.REMEDIATED),
        (FindingStatus.FALSE_POSITIVE, FindingStatus.CONFIRMED),
        (FindingStatus.DISCOVERED, FindingStatus.FALSE_POSITIVE),
    ]
    assert [e.comment for e in events] == ["Key rotated", "Actually real", "Test fixture"]


def test_events_are_scoped_to_their_finding(session, service) -> None:
    first = add_finding(session)
    second = add_finding(session)

    service.change_status(first.id, FindingStatus.CONFIRMED)

    assert len(service.list_events(first.id)) == 1
    assert service.list_events(second.id) == []


def test_list_events_for_missing_finding_raises_not_found(service) -> None:
    with pytest.raises(FindingNotFoundError):
        service.list_events(uuid4())


def test_database_failure_rolls_back_and_raises_service_error(
    session, service, monkeypatch, caplog
) -> None:
    finding = add_finding(session)

    def fail_commit() -> None:
        raise OperationalError("COMMIT", {}, Exception("connection lost to db-host"))

    monkeypatch.setattr(session, "commit", fail_commit)

    with pytest.raises(FindingServiceError):
        service.change_status(finding.id, FindingStatus.CONFIRMED, comment="private note")

    monkeypatch.undo()
    session.expire_all()
    assert session.get(Finding, finding.id).status == FindingStatus.DISCOVERED
    assert event_count(session) == 0
    assert "db-host" not in caplog.text
    assert "private note" not in caplog.text
