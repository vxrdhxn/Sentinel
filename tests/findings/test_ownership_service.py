"""FindingService owner changes, remediation notes and owner filtering.

Uses an in-memory SQLite database, so no live PostgreSQL instance is required.
"""

from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.app.findings.service import (
    FindingFilters,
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


def add_finding(session: Session, owner: str | None = None) -> Finding:
    secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{uuid4()}")
    session.add(secret)
    session.flush()
    finding = Finding(
        secret_id=secret.id,
        source=FindingSource.GIT,
        repository="org/repo",
        confidence=0.9,
        severity=Severity.HIGH,
        status=FindingStatus.DISCOVERED,
        owner=owner,
    )
    session.add(finding)
    session.commit()
    return finding


def event_count(session: Session) -> int:
    return session.execute(select(func.count()).select_from(FindingEvent)).scalar_one()


def stored_owner(session: Session, finding_id) -> str | None:
    session.expire_all()
    return session.get(Finding, finding_id).owner


def test_set_owner_persists_and_records_event(session, service) -> None:
    finding = add_finding(session)

    updated = service.change_owner(finding.id, "platform-team")

    assert updated.owner == "platform-team"
    assert stored_owner(session, finding.id) == "platform-team"
    [event] = service.list_events(finding.id)
    assert event.event_type == FindingEventType.OWNER_CHANGED
    assert (event.from_owner, event.to_owner) == (None, "platform-team")
    assert event.from_status is None and event.to_status is None
    assert event.actor == SYSTEM_ACTOR
    assert event.comment is None


def test_reassign_owner_records_previous_owner(session, service) -> None:
    finding = add_finding(session, owner="platform-team")

    service.change_owner(finding.id, "payments-team")

    [event] = service.list_events(finding.id)
    assert (event.from_owner, event.to_owner) == ("platform-team", "payments-team")


def test_clear_owner(session, service) -> None:
    finding = add_finding(session, owner="platform-team")

    updated = service.change_owner(finding.id, None)

    assert updated.owner is None
    assert stored_owner(session, finding.id) is None
    [event] = service.list_events(finding.id)
    assert (event.from_owner, event.to_owner) == ("platform-team", None)


@pytest.mark.parametrize("owner", ["platform-team", None])
def test_unchanged_owner_records_nothing(session, service, owner) -> None:
    finding = add_finding(session, owner=owner)

    updated = service.change_owner(finding.id, owner)

    assert updated.owner == owner
    assert event_count(session) == 0


def test_change_owner_missing_finding(session, service) -> None:
    with pytest.raises(FindingNotFoundError):
        service.change_owner(uuid4(), "platform-team")
    assert event_count(session) == 0


def test_add_note_records_event(session, service) -> None:
    finding = add_finding(session)

    event = service.add_note(finding.id, "Rotation scheduled with the payments team")

    assert event.id is not None
    assert event.finding_id == finding.id
    assert event.event_type == FindingEventType.NOTE_ADDED
    assert event.comment == "Rotation scheduled with the payments team"
    assert event.actor == SYSTEM_ACTOR
    assert event.from_status is None and event.to_owner is None
    assert service.list_events(finding.id) == [event]


def test_add_note_does_not_change_the_finding(session, service) -> None:
    finding = add_finding(session, owner="platform-team")

    service.add_note(finding.id, "Waiting on vendor")

    session.expire_all()
    stored = session.get(Finding, finding.id)
    assert stored.status == FindingStatus.DISCOVERED
    assert stored.owner == "platform-team"


def test_add_note_missing_finding(session, service) -> None:
    with pytest.raises(FindingNotFoundError):
        service.add_note(uuid4(), "note")
    assert event_count(session) == 0


def test_history_mixes_event_types_newest_first(session, service) -> None:
    finding = add_finding(session)

    service.change_status(finding.id, FindingStatus.CONFIRMED)
    service.change_owner(finding.id, "platform-team")
    service.add_note(finding.id, "Rotation scheduled")

    assert [e.event_type for e in service.list_events(finding.id)] == [
        FindingEventType.NOTE_ADDED,
        FindingEventType.OWNER_CHANGED,
        FindingEventType.STATUS_CHANGED,
    ]


@pytest.mark.parametrize("action", ["owner", "note"])
def test_database_failure_rolls_back(session, service, monkeypatch, caplog, action) -> None:
    finding = add_finding(session)

    def fail_commit() -> None:
        raise OperationalError("COMMIT", {}, Exception("connection lost to db-host"))

    monkeypatch.setattr(session, "commit", fail_commit)

    with pytest.raises(FindingServiceError):
        if action == "owner":
            service.change_owner(finding.id, "platform-team")
        else:
            service.add_note(finding.id, "private remediation detail")

    monkeypatch.undo()
    assert stored_owner(session, finding.id) is None
    assert event_count(session) == 0
    assert "db-host" not in caplog.text
    assert "private remediation detail" not in caplog.text


def test_list_findings_filters_by_owner(session, service) -> None:
    owned = add_finding(session, owner="platform-team")
    add_finding(session, owner="payments-team")
    add_finding(session)

    page = service.list_findings(FindingFilters(owner="platform-team"))

    assert page.total == 1
    assert [f.id for f in page.items] == [owned.id]
