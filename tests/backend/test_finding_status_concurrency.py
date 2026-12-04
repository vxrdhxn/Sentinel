"""Concurrent status changes on PostgreSQL: the row lock serializes them.

Transaction A locks a finding and moves it to ``confirmed`` without committing.
Transaction B then asks for the same change. B must wait for A, see the new
status, and be rejected, instead of both succeeding and writing two events.
"""

import threading

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.findings.lifecycle import InvalidFindingTransitionError
from backend.app.findings.service import FindingService
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import FindingEvent
from backend.app.models.secret import Secret, SecretType
from backend.app.repositories.finding_repository import FindingRepository


@pytest.fixture
def engine():
    engine = create_engine(settings.database_url)
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_concurrent_identical_status_changes_apply_once(engine) -> None:
    with Session(engine) as setup:
        secret = Secret(secret_type=SecretType.API_KEY, fingerprint="fp-concurrency")
        setup.add(secret)
        setup.flush()
        finding = Finding(
            secret_id=secret.id,
            source=FindingSource.GIT,
            repository="org/repo",
            confidence=0.9,
            severity=Severity.HIGH,
            status=FindingStatus.DISCOVERED,
        )
        setup.add(finding)
        setup.commit()
        finding_id = finding.id

    outcome: dict[str, object] = {}

    def second_request() -> None:
        with Session(engine) as session_b:
            try:
                FindingService(session_b).change_status(finding_id, FindingStatus.CONFIRMED)
                outcome["result"] = "applied"
            except InvalidFindingTransitionError as exc:
                outcome["result"] = exc

    with Session(engine) as session_a:
        locked = FindingRepository(session_a).get_for_update(finding_id)
        locked.status = FindingStatus.CONFIRMED
        session_a.flush()

        worker = threading.Thread(target=second_request)
        worker.start()
        worker.join(timeout=1.0)
        assert worker.is_alive(), "second transaction should be waiting on the row lock"

        session_a.commit()

    worker.join(timeout=10.0)
    assert not worker.is_alive()

    result = outcome["result"]
    assert isinstance(result, InvalidFindingTransitionError)
    assert result.current == FindingStatus.CONFIRMED

    with Session(engine) as check:
        assert check.execute(select(func.count()).select_from(FindingEvent)).scalar_one() == 0
