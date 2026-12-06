"""PostgresScanStore against PostgreSQL (localhost:5433, see docker-compose.yml)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.models.finding import Finding
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.risk.models import RiskBreakdown, RiskScoreResult, RiskSeverity
from backend.app.scanners.models import ScannerMetadata
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.postgres_store import INTERRUPTED_ERROR, PostgresScanStore
from backend.app.scans.store import ScanRecord, ScanStoreError

BASE_TIME = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)
TARGETS = ("repo-1", "repo-2")


@pytest.fixture
def session_factory(postgres_engine) -> sessionmaker[Session]:  # type: ignore[no-untyped-def]
    factory = sessionmaker(bind=postgres_engine, expire_on_commit=False)
    with factory() as db:
        for target_id in TARGETS:
            db.add(RepositoryTargetRecord(id=target_id, provider="github", url=f"/{target_id}"))
        db.commit()
    return factory


@pytest.fixture
def store(session_factory: sessionmaker[Session]) -> PostgresScanStore:
    return PostgresScanStore(session_factory)


def make_record(
    target_id: str = "repo-1",
    status: ScanExecutionStatus = ScanExecutionStatus.COMPLETED,
    minutes: int = 0,
) -> ScanRecord:
    job = ScanJob(
        target_id=target_id,
        status=status,
        created_at=BASE_TIME + timedelta(minutes=minutes),
    )
    return ScanRecord(job=job, execution=ScanExecution(scan_id=job.id, status=status))


def make_finding() -> NormalizedFinding:
    return NormalizedFinding(
        secret_type=SecretType.CLOUD_CREDENTIAL,
        source="repo-1",
        location="config/settings.py:42",
        confidence=0.9,
        metadata=ScannerMetadata(scanner_name="gitleaks", detection_method="aws-access-key"),
    )


def make_risk() -> RiskScoreResult:
    return RiskScoreResult(
        score=62.0,
        severity=RiskSeverity.HIGH,
        breakdown=RiskBreakdown(
            secret_type=30.0, confidence=20.0, exposure=12.0, source=0.0, resource_impact=0.0
        ),
    )


def ids(records: list[ScanRecord]) -> list[UUID]:
    return [record.job.id for record in records]


def test_get_missing_scan_returns_none(store: PostgresScanStore) -> None:
    assert store.get(make_record().job.id) is None


def test_save_and_get_round_trip(store: PostgresScanStore) -> None:
    record = make_record(status=ScanExecutionStatus.PENDING)

    store.save(record)

    assert store.get(record.job.id) == record


def test_save_updates_existing_scan(store: PostgresScanStore) -> None:
    record = make_record(status=ScanExecutionStatus.PENDING)
    store.save(record)
    finished = ScanRecord(
        job=record.job.model_copy(update={"status": ScanExecutionStatus.FAILED}),
        execution=record.execution.model_copy(
            update={
                "status": ScanExecutionStatus.FAILED,
                "started_at": BASE_TIME,
                "failed_at": BASE_TIME + timedelta(seconds=5),
                "finding_count": 2,
                "error": "scan execution failed",
            }
        ),
    )

    store.save(finished)

    assert store.get(record.job.id) == finished
    assert store.list(limit=10)[1] == 1


def test_save_if_status_only_saves_matching_status(store: PostgresScanStore) -> None:
    record = make_record(status=ScanExecutionStatus.RUNNING)
    store.save(record)
    cancelled = ScanRecord(
        job=record.job.model_copy(update={"status": ScanExecutionStatus.CANCELLED}),
        execution=record.execution.model_copy(
            update={"status": ScanExecutionStatus.CANCELLED, "cancelled_at": BASE_TIME}
        ),
    )

    assert store.save_if_status(cancelled, ScanExecutionStatus.PENDING) is False
    assert store.get(record.job.id) == record
    assert store.save_if_status(cancelled, ScanExecutionStatus.RUNNING) is True
    assert store.get(record.job.id) == cancelled


def test_save_if_status_for_missing_scan_returns_false(store: PostgresScanStore) -> None:
    record = make_record(status=ScanExecutionStatus.PENDING)

    assert store.save_if_status(record, ScanExecutionStatus.PENDING) is False
    assert store.get(record.job.id) is None


def test_scans_survive_a_new_store_instance(session_factory: sessionmaker[Session]) -> None:
    record = make_record()
    PostgresScanStore(session_factory).save(record)

    assert PostgresScanStore(session_factory).get(record.job.id) == record


def test_list_empty_store(store: PostgresScanStore) -> None:
    assert store.list(limit=10) == ([], 0)


def test_list_returns_newest_first(store: PostgresScanStore) -> None:
    old, new, middle = make_record(minutes=0), make_record(minutes=2), make_record(minutes=1)
    for record in (old, new, middle):
        store.save(record)

    items, total = store.list(limit=10)

    assert ids(items) == [new.job.id, middle.job.id, old.job.id]
    assert total == 3


def test_list_filters_by_target_and_status(store: PostgresScanStore) -> None:
    match = make_record("repo-1", ScanExecutionStatus.FAILED)
    store.save(match)
    store.save(make_record("repo-1", ScanExecutionStatus.COMPLETED))
    store.save(make_record("repo-2", ScanExecutionStatus.FAILED))

    items, total = store.list(target_id="repo-1", status=ScanExecutionStatus.FAILED, limit=10)

    assert ids(items) == [match.job.id]
    assert total == 1
    assert store.list(target_id="repo-1", limit=10)[1] == 2
    assert store.list(status=ScanExecutionStatus.FAILED, limit=10)[1] == 2
    assert store.list(target_id="unknown", limit=10) == ([], 0)


def test_list_paginates_and_reports_total(store: PostgresScanStore) -> None:
    records = [make_record(minutes=minute) for minute in range(5)]
    for record in records:
        store.save(record)
    newest_first = ids(list(reversed(records)))

    first_page, total = store.list(limit=2, offset=0)
    second_page, _ = store.list(limit=2, offset=2)
    past_end, past_total = store.list(limit=2, offset=10)

    assert ids(first_page) == newest_first[:2]
    assert ids(second_page) == newest_first[2:4]
    assert total == past_total == 5
    assert past_end == []


def test_fail_interrupted_fails_only_unfinished_scans(store: PostgresScanStore) -> None:
    running = make_record(status=ScanExecutionStatus.RUNNING)
    pending = make_record(status=ScanExecutionStatus.PENDING)
    completed = make_record(status=ScanExecutionStatus.COMPLETED)
    for record in (running, pending, completed):
        store.save(record)
    now = BASE_TIME + timedelta(hours=1)

    assert store.fail_interrupted(now) == 2

    for record in (running, pending):
        recovered = store.get(record.job.id)
        assert recovered is not None
        assert recovered.job.status == ScanExecutionStatus.FAILED
        assert recovered.execution.status == ScanExecutionStatus.FAILED
        assert recovered.execution.failed_at == now
        assert recovered.execution.error == INTERRUPTED_ERROR
    assert store.get(completed.job.id) == completed
    assert store.fail_interrupted(now) == 0


def test_findings_are_linked_to_the_scan_that_detected_them(
    store: PostgresScanStore,
    session_factory: sessionmaker[Session],
) -> None:
    first, second = make_record(), make_record(minutes=1)
    store.save(first)
    store.save(second)
    finding, risk = make_finding(), make_risk()
    recorder = SessionFindingRecorder(session_factory)

    recorder.record([(finding, risk)], target_id="repo-1", scan_id=first.job.id)
    with session_factory() as db:
        assert db.scalars(select(Finding.last_scan_id)).all() == [first.job.id]

    recorder.record([(finding, risk)], target_id="repo-1", scan_id=second.job.id)
    with session_factory() as db:
        assert db.scalars(select(Finding.last_scan_id)).all() == [second.job.id]


def test_database_errors_become_scan_store_errors() -> None:
    def broken_session() -> Session:
        return Session(create_engine("postgresql+psycopg2://nobody:wrong@localhost:1/none"))

    store = PostgresScanStore(broken_session)

    with pytest.raises(ScanStoreError, match="failed to read scans"):
        store.get(make_record().job.id)
    with pytest.raises(ScanStoreError, match="failed to save scans"):
        store.save(make_record())
