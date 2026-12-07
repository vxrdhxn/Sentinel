"""Development seed data (#125), against the PostgreSQL test database."""

import io

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.auth.security import verify_password
from backend.app.config import settings
from backend.app.models.finding import Finding, FindingStatus
from backend.app.models.finding_event import FindingEvent
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.models.scan import ScanJobRecord
from backend.app.models.user import User
from backend.scripts.seed_dev_data import DEFAULT_PASSWORD, FINDINGS, TARGETS, USERS, main


@pytest.fixture
def session_factory(postgres_engine) -> sessionmaker[Session]:  # type: ignore[no-untyped-def]
    return sessionmaker(bind=postgres_engine, expire_on_commit=False)


def run(session_factory, *argv: str, stdin: str = "") -> int:  # type: ignore[no-untyped-def]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("sys.stdin", io.StringIO(stdin))
        return main(list(argv), session_factory=session_factory)


def count(session_factory, model) -> int:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(model)) or 0


def test_seeds_users_targets_scans_and_findings(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    assert run(session_factory) == 0

    expected_findings = sum(len(items) for _, items in FINDINGS.values())
    assert count(session_factory, User) == len(USERS)
    assert count(session_factory, RepositoryTargetRecord) == len(TARGETS)
    assert count(session_factory, ScanJobRecord) == len(TARGETS) + 1
    assert count(session_factory, Finding) == expected_findings
    output = capsys.readouterr().out
    assert f"{expected_findings} finding(s)" in output
    assert "admin@example.com" in output
    assert DEFAULT_PASSWORD not in output


def test_findings_look_like_triaged_scan_results(session_factory) -> None:  # type: ignore[no-untyped-def]
    run(session_factory)

    with session_factory() as db:
        findings = db.scalars(select(Finding)).all()
        statuses = {finding.status for finding in findings}
        assert statuses == {
            FindingStatus.DISCOVERED,
            FindingStatus.CONFIRMED,
            FindingStatus.REMEDIATED,
            FindingStatus.FALSE_POSITIVE,
        }
        assert all(finding.risk_score is not None for finding in findings)
        assert all(finding.last_scan_id is not None for finding in findings)
        assert any(finding.owner == "payments-team" for finding in findings)
        events = db.scalars(select(FindingEvent)).all()
        assert {event.actor for event in events} == {"analyst@example.com"}
        assert any(event.event_type == "note_added" and event.comment for event in events)


def test_running_twice_changes_nothing(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    run(session_factory)
    before = [
        count(session_factory, model) for model in (User, ScanJobRecord, Finding, FindingEvent)
    ]

    assert run(session_factory) == 0

    after = [
        count(session_factory, model) for model in (User, ScanJobRecord, Finding, FindingEvent)
    ]
    assert after == before
    assert "Created 0 user(s), 0 target(s), 0 scan(s) and 0 finding(s)" in capsys.readouterr().out


def test_password_from_stdin(session_factory) -> None:  # type: ignore[no-untyped-def]
    run(session_factory, "--password-stdin", stdin="another-dev-password\n")

    with session_factory() as db:
        admin = db.scalar(select(User).where(User.email == "admin@example.com"))
        assert admin is not None
        assert verify_password("another-dev-password", admin.password_hash)


def test_refuses_to_run_in_production(session_factory, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "environment", "production")

    assert run(session_factory) == 1

    assert "ENVIRONMENT=production" in capsys.readouterr().err
    assert count(session_factory, User) == 0
