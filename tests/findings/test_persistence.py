"""Unit tests for FindingPersistenceService.

Uses an in-memory SQLite database, so no live PostgreSQL instance is required.
"""

import logging

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.findings.persistence import (
    FindingPersistenceError,
    FindingPersistenceService,
    SessionFindingRecorder,
    detection_fingerprint,
    split_location,
)
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret
from backend.app.repositories.finding_repository import FindingRepository
from backend.app.risk.models import RiskBreakdown, RiskScoreResult, RiskSeverity
from backend.app.scanners.models import Liveness, ScannerMetadata

SENSITIVE = "AKIAIOSFODNN7EXAMPLE"


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture
def service(session: Session) -> FindingPersistenceService:
    return FindingPersistenceService(session)


def make_finding(**overrides: object) -> NormalizedFinding:
    values: dict[str, object] = {
        "secret_type": SecretType.CLOUD_CREDENTIAL,
        "source": "org/repo",
        "location": "config/settings.py:42",
        "confidence": 0.9,
        "metadata": ScannerMetadata(scanner_name="gitleaks", detection_method="aws-access-key"),
    }
    values.update(overrides)
    return NormalizedFinding(**values)


def make_risk(score: float = 62.0, severity: RiskSeverity = RiskSeverity.HIGH) -> RiskScoreResult:
    return RiskScoreResult(
        score=score,
        severity=severity,
        breakdown=RiskBreakdown(
            secret_type=30.0, confidence=20.0, exposure=12.0, source=0.0, resource_impact=0.0
        ),
    )


def count(session: Session, model: type) -> int:
    return session.execute(select(func.count()).select_from(model)).scalar_one()


def test_successful_finding_persistence(session: Session, service) -> None:
    result = service.persist(make_finding(), make_risk())

    assert result.created is True
    stored = session.get(Finding, result.finding_id)
    assert stored is not None
    assert stored.source == FindingSource.GIT
    assert stored.repository == "org/repo"
    assert stored.file_path == "config/settings.py"
    assert stored.line_number == 42
    assert stored.confidence == 0.9
    assert stored.status == FindingStatus.DISCOVERED


def test_associated_secret_persistence(session: Session, service) -> None:
    finding = make_finding()

    result = service.persist(finding, make_risk())

    secret = session.get(Secret, result.secret_id)
    assert secret is not None
    assert secret.secret_type == "cloud_credential"
    assert secret.fingerprint == detection_fingerprint(finding)


def test_unknown_secret_type_is_persisted(session: Session, service) -> None:
    result = service.persist(make_finding(secret_type=SecretType.UNKNOWN), make_risk())

    assert session.get(Secret, result.secret_id).secret_type == "unknown"


def test_risk_score_persistence(session: Session, service) -> None:
    result = service.persist(make_finding(), make_risk(score=87.5, severity=RiskSeverity.CRITICAL))

    assert session.get(Finding, result.finding_id).risk_score == 87.5


@pytest.mark.parametrize("severity", list(RiskSeverity))
def test_severity_persistence(session: Session, service, severity: RiskSeverity) -> None:
    result = service.persist(make_finding(), make_risk(severity=severity))

    assert session.get(Finding, result.finding_id).severity == Severity(severity.value)


def test_custom_finding_source(session: Session) -> None:
    service = FindingPersistenceService(session, source=FindingSource.CICD)

    result = service.persist(make_finding(), make_risk())

    assert session.get(Finding, result.finding_id).source == FindingSource.CICD


def test_multiple_findings(session: Session, service) -> None:
    items = [
        (make_finding(location="a.py:1"), make_risk()),
        (make_finding(location="b.py:2", secret_type=SecretType.PRIVATE_KEY), make_risk()),
        (make_finding(location="c.env"), make_risk()),
    ]

    results = service.persist_many(items)

    assert len(results) == 3
    assert all(r.created for r in results)
    assert count(session, Finding) == 3
    assert count(session, Secret) == 3


def test_empty_batch(session: Session, service) -> None:
    assert service.persist_many([]) == []
    assert count(session, Finding) == 0


def test_duplicate_secret_is_not_recreated(session: Session, service) -> None:
    first = service.persist(make_finding(), make_risk(score=40.0, severity=RiskSeverity.MEDIUM))
    second = service.persist(make_finding(), make_risk(score=80.0, severity=RiskSeverity.CRITICAL))

    assert second.secret_id == first.secret_id
    assert second.finding_id == first.finding_id
    assert second.created is False
    assert count(session, Secret) == 1
    assert count(session, Finding) == 1

    stored = session.get(Finding, first.finding_id)
    assert stored.risk_score == 80.0
    assert stored.severity == Severity.CRITICAL


def test_duplicate_within_same_batch(session: Session, service) -> None:
    results = service.persist_many([(make_finding(), make_risk()), (make_finding(), make_risk())])

    assert results[0].secret_id == results[1].secret_id
    assert [r.created for r in results] == [True, False]
    assert count(session, Secret) == 1


def test_database_failure_is_controlled(session: Session, service, monkeypatch) -> None:
    def fail_commit() -> None:
        raise OperationalError("COMMIT", {}, Exception(f"connection lost near {SENSITIVE}"))

    monkeypatch.setattr(session, "commit", fail_commit)

    with pytest.raises(FindingPersistenceError) as exc_info:
        service.persist(make_finding(), make_risk())

    assert str(exc_info.value) == "failed to persist findings"
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__suppress_context__ is True


def test_transaction_rollback_on_partial_failure(session: Session, service, monkeypatch) -> None:
    original_add = FindingRepository.add
    calls = {"n": 0}

    def flaky_add(self, instance):
        calls["n"] += 1
        if calls["n"] == 2:
            raise IntegrityError("INSERT", {}, Exception("constraint violated"))
        return original_add(self, instance)

    monkeypatch.setattr(FindingRepository, "add", flaky_add)

    with pytest.raises(FindingPersistenceError):
        service.persist_many(
            [
                (make_finding(location="a.py:1"), make_risk()),
                (make_finding(location="b.py:2"), make_risk()),
            ]
        )

    assert count(session, Secret) == 0
    assert count(session, Finding) == 0


def test_service_usable_after_failure(session: Session, service, monkeypatch) -> None:
    original_commit = session.commit
    attempts = {"n": 0}

    def commit_once_failing() -> None:
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise OperationalError("COMMIT", {}, Exception("transient"))
        original_commit()

    monkeypatch.setattr(session, "commit", commit_once_failing)

    with pytest.raises(FindingPersistenceError):
        service.persist(make_finding(), make_risk())

    assert service.persist(make_finding(), make_risk()).created is True


@pytest.mark.parametrize(
    "items",
    [
        [None],
        [(make_finding(), None)],
        [(None, make_risk())],
        [("finding", "risk")],
        [(make_finding(),)],
        [{"finding": make_finding(), "risk": make_risk()}],
    ],
)
def test_invalid_domain_data(session: Session, service, items) -> None:
    with pytest.raises(FindingPersistenceError, match="invalid finding data"):
        service.persist_many(items)

    assert count(session, Finding) == 0


def test_invalid_item_rejects_whole_batch(session: Session, service) -> None:
    with pytest.raises(FindingPersistenceError):
        service.persist_many([(make_finding(), make_risk()), (make_finding(), None)])

    assert count(session, Finding) == 0


def test_no_plaintext_in_errors_or_logs(session: Session, service, monkeypatch, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="backend.app.findings.persistence")
    finding = make_finding(source=f"org/{SENSITIVE}", location=f"{SENSITIVE}.env")

    def fail_commit() -> None:
        raise OperationalError("COMMIT", {"v": SENSITIVE}, Exception(SENSITIVE))

    monkeypatch.setattr(session, "commit", fail_commit)

    with pytest.raises(FindingPersistenceError) as exc_info:
        service.persist(finding, make_risk())

    assert SENSITIVE not in str(exc_info.value)
    assert SENSITIVE not in caplog.text
    assert "OperationalError" in caplog.text


def test_success_logs_contain_no_finding_data(session: Session, service, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="backend.app.findings.persistence")

    service.persist(make_finding(source=f"org/{SENSITIVE}"), make_risk())

    assert SENSITIVE not in caplog.text


def test_fingerprint_is_deterministic_and_opaque() -> None:
    finding = make_finding(source=f"org/{SENSITIVE}")

    assert detection_fingerprint(finding) == detection_fingerprint(
        make_finding(source=f"org/{SENSITIVE}")
    )
    assert SENSITIVE not in detection_fingerprint(finding)
    assert len(detection_fingerprint(finding)) == 64


def test_fingerprint_differs_by_location() -> None:
    assert detection_fingerprint(make_finding(location="a.py:1")) != detection_fingerprint(
        make_finding(location="a.py:2")
    )


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("config.py:42", ("config.py", 42)),
        ("dir/file.env", ("dir/file.env", None)),
        ("C:\\repo\\file.py:7", ("C:\\repo\\file.py", 7)),
        ("weird:name", ("weird:name", None)),
        (":5", (":5", None)),
    ],
)
def test_split_location(location: str, expected: tuple) -> None:
    assert split_location(location) == expected


# --- SessionFindingRecorder ------------------------------------------------------------


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_recorder_persists_with_a_fresh_session_and_closes_it(engine) -> None:
    opened: list[Session] = []

    def factory() -> Session:
        session = Session(engine)
        opened.append(session)
        return session

    recorder = SessionFindingRecorder(factory)

    persisted = recorder.record([(make_finding(), make_risk())])

    assert len(persisted) == 1 and persisted[0].created is True
    assert len(opened) == 1
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Finding)) == 1


def test_recorder_skips_database_when_there_are_no_findings() -> None:
    def factory() -> Session:
        raise AssertionError("no session should be opened")

    assert SessionFindingRecorder(factory).record([]) == []


def test_recorder_wraps_session_factory_failure(caplog: pytest.LogCaptureFixture) -> None:
    def factory() -> Session:
        raise OperationalError("SELECT 1", {}, Exception(f"password={SENSITIVE}"))

    with pytest.raises(FindingPersistenceError, match="failed to persist findings") as exc_info:
        SessionFindingRecorder(factory).record([(make_finding(), make_risk())])

    assert exc_info.value.__cause__ is None
    assert SENSITIVE not in caplog.text


def test_recorder_uses_configured_source(engine) -> None:
    recorder = SessionFindingRecorder(lambda: Session(engine), source=FindingSource.CICD)

    recorder.record([(make_finding(), make_risk())])

    with Session(engine) as db:
        assert db.scalars(select(Finding)).one().source == FindingSource.CICD


# --- owners from CODEOWNERS (#131) -----------------------------------------------------


def owner_events(session: Session) -> list:  # type: ignore[type-arg]
    from backend.app.models.finding_event import FindingEvent

    return list(session.scalars(select(FindingEvent)))


def test_new_finding_gets_the_suggested_owner_with_an_audit_event(
    service: FindingPersistenceService, session: Session
) -> None:
    stored = service.persist(make_finding(suggested_owner="@acme/payments"), make_risk())

    finding = session.get(Finding, stored.finding_id)
    assert finding is not None
    assert finding.owner == "@acme/payments"
    [event] = owner_events(session)
    assert event.actor == "codeowners"
    assert (event.from_owner, event.to_owner) == (None, "@acme/payments")


def test_unowned_existing_finding_gets_the_suggested_owner(
    service: FindingPersistenceService, session: Session
) -> None:
    first = service.persist(make_finding(), make_risk())

    service.persist(make_finding(suggested_owner="@acme/payments"), make_risk())

    finding = session.get(Finding, first.finding_id)
    assert finding is not None
    assert finding.owner == "@acme/payments"


def test_an_assigned_owner_is_never_overwritten(
    service: FindingPersistenceService, session: Session
) -> None:
    first = service.persist(make_finding(), make_risk())
    finding = session.get(Finding, first.finding_id)
    assert finding is not None
    finding.owner = "security-team"
    session.commit()

    service.persist(make_finding(suggested_owner="@acme/payments"), make_risk())

    assert finding.owner == "security-team"
    assert owner_events(session) == []


def test_no_suggestion_leaves_the_finding_unowned(
    service: FindingPersistenceService, session: Session
) -> None:
    stored = service.persist(make_finding(), make_risk())

    finding = session.get(Finding, stored.finding_id)
    assert finding is not None
    assert finding.owner is None
    assert owner_events(session) == []


# --- secret validation (#156) ---------------------------------------------------------


def test_liveness_is_recorded_with_its_check_time(session: Session, service) -> None:
    persisted = service.persist(make_finding(liveness=Liveness.ACTIVE), make_risk())
    finding = session.get(Finding, persisted.finding_id)
    assert finding.liveness == Liveness.ACTIVE
    assert finding.liveness_checked_at is not None


def test_unchecked_finding_has_no_liveness(session: Session, service) -> None:
    persisted = service.persist(make_finding(), make_risk())
    finding = session.get(Finding, persisted.finding_id)
    assert finding.liveness is None
    assert finding.liveness_checked_at is None


def test_a_later_check_replaces_liveness_and_no_check_keeps_it(session: Session, service) -> None:
    first = service.persist(make_finding(liveness=Liveness.ACTIVE), make_risk())
    service.persist(make_finding(liveness=Liveness.INACTIVE), make_risk())
    finding = session.get(Finding, first.finding_id)
    assert finding.liveness == Liveness.INACTIVE
    checked_at = finding.liveness_checked_at

    service.persist(make_finding(), make_risk())
    session.refresh(finding)
    assert finding.liveness == Liveness.INACTIVE
    assert finding.liveness_checked_at == checked_at


def test_context_is_stored(session: Session, service) -> None:
    from datetime import UTC, datetime

    result = service.persist(
        make_finding(
            file_context="configuration",
            commit="abc123",
            commit_author="Dev One",
            committed_at=datetime(2026, 1, 2, tzinfo=UTC),
            value_fingerprint="f" * 64,
            present_in_current_tree=False,
        ),
        make_risk(),
    )

    stored = session.get(Finding, result.finding_id)
    assert stored is not None
    assert stored.file_context == "configuration"
    assert stored.commit_sha == "abc123"
    assert stored.commit_author == "Dev One"
    assert stored.value_fingerprint == "f" * 64
    assert stored.in_current_tree is False


def test_the_earliest_commit_is_kept_as_the_origin(session: Session, service) -> None:
    from datetime import UTC, datetime

    later = make_finding(commit="later", committed_at=datetime(2026, 3, 1, tzinfo=UTC))
    earlier = make_finding(commit="earlier", committed_at=datetime(2026, 1, 1, tzinfo=UTC))

    [first] = service.persist_many([(later, make_risk())])
    service.persist_many([(earlier, make_risk())])
    service.persist_many([(later, make_risk())])

    stored = session.get(Finding, first.finding_id)
    assert stored is not None
    assert stored.commit_sha == "earlier"


def test_presence_is_true_if_any_detection_is_in_the_current_tree(
    session: Session, service
) -> None:
    history = make_finding(present_in_current_tree=False)
    current = make_finding(present_in_current_tree=True)

    [first, _] = service.persist_many([(history, make_risk()), (current, make_risk())])
    stored = session.get(Finding, first.finding_id)
    assert stored is not None
    assert stored.in_current_tree is True

    # A later scan that cannot tell leaves the last answer in place.
    service.persist_many([(make_finding(), make_risk())])
    session.refresh(stored)
    assert stored.in_current_tree is True
