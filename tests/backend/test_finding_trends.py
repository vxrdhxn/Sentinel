"""Finding trends (#146): the daily reconstruction, and the API on SQLite."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.findings.service import FindingService
from backend.app.findings.trends import StatusTransition, compute_trends, window_start
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import FindingEvent, FindingEventType
from backend.app.models.secret import Secret, SecretType

TODAY = date(2026, 12, 7)


def at(days_ago: int, hour: int = 12) -> datetime:
    day = TODAY - timedelta(days=days_ago)
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)


# --- compute_trends -------------------------------------------------------------------


def test_one_entry_per_day_oldest_first() -> None:
    days = compute_trends(days=7, today=TODAY, open_now=0, created=[], transitions=[])

    assert [day.date for day in days] == [TODAY - timedelta(days=n) for n in range(6, -1, -1)]
    assert all(day.opened == day.resolved == day.reopened == day.open == 0 for day in days)


def test_open_count_is_reconstructed_backwards_from_now() -> None:
    created = [at(5), at(5), at(3)]
    transitions = [
        StatusTransition(at(2), "discovered", "remediated"),
        StatusTransition(at(1), "remediated", "discovered"),  # reopened by a rescan
        StatusTransition(at(1), "confirmed", "false_positive"),
        StatusTransition(at(0), "discovered", "confirmed"),  # open -> open: no change
    ]
    # Before the window: 4 findings were already open; 3 created; 1 resolved, 1 reopened,
    # 1 more resolved: 4 + 3 - 1 + 1 - 1 = 6 open now.
    days = compute_trends(days=7, today=TODAY, open_now=6, created=created, transitions=transitions)
    by_day = {(TODAY - day.date).days: day for day in days}

    assert [by_day[n].open for n in range(6, -1, -1)] == [4, 6, 6, 7, 6, 6, 6]
    assert by_day[5].opened == 2
    assert by_day[3].opened == 1
    assert by_day[2].resolved == 1
    assert by_day[1].reopened == 1
    assert by_day[1].resolved == 1
    assert sum(day.reopened for day in days) == 1


def test_events_before_the_window_are_ignored() -> None:
    days = compute_trends(
        days=7,
        today=TODAY,
        open_now=2,
        created=[at(30)],
        transitions=[StatusTransition(at(10), "discovered", "remediated")],
    )

    assert all(day.open == 2 for day in days)
    assert sum(day.opened + day.resolved for day in days) == 0


def test_resolved_to_resolved_is_not_counted() -> None:
    days = compute_trends(
        days=7,
        today=TODAY,
        open_now=0,
        created=[],
        transitions=[StatusTransition(at(1), "false_positive", "remediated")],
    )

    assert sum(day.resolved + day.reopened for day in days) == 0
    assert all(day.open == 0 for day in days)


def test_naive_timestamps_are_utc() -> None:
    naive = at(0).replace(tzinfo=None)
    days = compute_trends(days=7, today=TODAY, open_now=1, created=[naive], transitions=[])

    assert days[-1].opened == 1
    assert days[-2].open == 0


def test_window_start_is_midnight_utc() -> None:
    assert window_start(7, TODAY) == datetime(2026, 12, 1, tzinfo=UTC)


# --- API, on SQLite -------------------------------------------------------------------


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine, expire_on_commit=False)
    finally:
        engine.dispose()


@pytest.fixture
def client(session_factory, admin_user) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


def add_finding(
    db: Session, created_at: datetime, status: FindingStatus, target_id: str | None = None
) -> Finding:
    secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{uuid4()}")
    db.add(secret)
    db.flush()
    finding = Finding(
        secret_id=secret.id,
        target_id=target_id,
        source=FindingSource.GIT,
        repository="org/repo",
        confidence=0.9,
        severity=Severity.HIGH,
        status=status,
        created_at=created_at,
        updated_at=created_at,
    )
    db.add(finding)
    db.flush()
    return finding


def add_transition(db: Session, finding: Finding, when: datetime, before: str, after: str) -> None:
    db.add(
        FindingEvent(
            finding_id=finding.id,
            event_type=FindingEventType.STATUS_CHANGED,
            from_status=before,
            to_status=after,
            actor="analyst@example.com",
            created_at=when,
        )
    )


def test_service_reads_findings_and_events(session_factory) -> None:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        add_finding(db, at(20), FindingStatus.DISCOVERED)
        fixed = add_finding(db, at(3), FindingStatus.REMEDIATED)
        add_transition(db, fixed, at(1), "discovered", "remediated")
        add_finding(db, at(0), FindingStatus.CONFIRMED, target_id="other")
        db.commit()

        days = FindingService(db).get_trends(7, today=TODAY)
        only_repo = FindingService(db).get_trends(7, target_id="other", today=TODAY)

    assert [day.open for day in days] == [1, 1, 1, 2, 2, 1, 2]
    assert days[3].opened == 1
    assert days[5].resolved == 1
    assert [day.open for day in only_repo] == [0, 0, 0, 0, 0, 0, 1]
    assert sum(day.resolved for day in only_repo) == 0


def test_trends_endpoint(client: TestClient, session_factory) -> None:  # type: ignore[no-untyped-def]
    now = datetime.now(UTC)
    with session_factory() as db:
        add_finding(db, now - timedelta(minutes=5), FindingStatus.DISCOVERED)
        db.commit()

    response = client.get("/api/v1/findings/trends", params={"days": 7})

    assert response.status_code == 200
    days = response.json()["days"]
    assert len(days) == 7
    assert days[-1] == {
        "date": now.date().isoformat(),
        "opened": 1,
        "resolved": 0,
        "reopened": 0,
        "open": 1,
    }
    assert days[0]["open"] == 0
    assert len(client.get("/api/v1/findings/trends").json()["days"]) == 30


@pytest.mark.parametrize("days", [0, 6, 366, "x"])
def test_trends_range_is_validated(client: TestClient, days: object) -> None:
    assert client.get("/api/v1/findings/trends", params={"days": days}).status_code == 422
