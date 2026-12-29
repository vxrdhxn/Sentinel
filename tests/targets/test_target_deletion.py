"""Deleting a target against PostgreSQL: scans go, findings stay (#115)."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.models.finding import Finding
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.models.scan import ScanExecutionRecord, ScanJobRecord
from backend.app.risk.models import RiskBreakdown, RiskScoreResult, RiskSeverity
from backend.app.scanners.models import ScannerMetadata
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.store import ScanRecord
from backend.app.targets.postgres_store import PostgresTargetStore
from backend.app.targets.store import TargetInUseError, TargetNotFoundError
from tests.auth_helpers import TEST_WORKSPACE_ID


@pytest.fixture
def session_factory(postgres_engine) -> sessionmaker[Session]:  # type: ignore[no-untyped-def]
    factory = sessionmaker(bind=postgres_engine, expire_on_commit=False)
    with factory() as db:
        for target_id in ("doomed", "kept"):
            db.add(RepositoryTargetRecord(id=target_id, provider="github", url=f"/{target_id}"))
        db.commit()
    return factory


def save_scan(
    factory: sessionmaker[Session],
    target_id: str,
    status: ScanExecutionStatus = ScanExecutionStatus.COMPLETED,
) -> ScanRecord:
    job = ScanJob(target_id=target_id, status=status)
    record = ScanRecord(job=job, execution=ScanExecution(scan_id=job.id, status=status))
    PostgresScanStore(factory).save(record)
    return record


def normalized_finding(source: str) -> NormalizedFinding:
    return NormalizedFinding(
        secret_type=SecretType.CLOUD_CREDENTIAL,
        source=source,
        location="config/settings.py:42",
        confidence=0.9,
        metadata=ScannerMetadata(scanner_name="gitleaks", detection_method="aws-access-key"),
    )


def risk_result() -> RiskScoreResult:
    return RiskScoreResult(
        score=62.0,
        severity=RiskSeverity.HIGH,
        breakdown=RiskBreakdown(
            secret_type=30.0, confidence=20.0, exposure=12.0, source=0.0, resource_impact=0.0
        ),
    )


def record_finding(factory: sessionmaker[Session], target_id: str, scan: ScanRecord) -> None:
    SessionFindingRecorder(factory).record(
        [(normalized_finding(target_id), risk_result())],
        target_id=target_id,
        scan_id=scan.job.id,
    )


def count(db: Session, model, *conditions) -> int:  # type: ignore[no-untyped-def]
    return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0


def test_delete_removes_target_and_scans_but_keeps_findings(
    session_factory: sessionmaker[Session],
) -> None:
    doomed_scan = save_scan(session_factory, "doomed")
    kept_scan = save_scan(session_factory, "kept")
    record_finding(session_factory, "doomed", doomed_scan)
    record_finding(session_factory, "kept", kept_scan)

    with session_factory() as db:
        PostgresTargetStore(db).delete("doomed")

    with session_factory() as db:
        assert db.get(RepositoryTargetRecord, (TEST_WORKSPACE_ID, "doomed")) is None
        assert count(db, ScanJobRecord, ScanJobRecord.target_id == "doomed") == 0
        assert (
            count(db, ScanExecutionRecord, ScanExecutionRecord.scan_id == doomed_scan.job.id) == 0
        )
        detached = db.scalars(select(Finding).where(Finding.repository == "doomed")).one()
        assert detached.target_id is None
        assert detached.last_scan_id is None
        # The other target is untouched.
        assert count(db, ScanJobRecord, ScanJobRecord.target_id == "kept") == 1
        kept = db.scalars(select(Finding).where(Finding.repository == "kept")).one()
        assert kept.target_id == "kept"
        assert kept.last_scan_id == kept_scan.job.id


@pytest.mark.parametrize("status", [ScanExecutionStatus.PENDING, ScanExecutionStatus.RUNNING])
def test_delete_refuses_target_with_unfinished_scan(
    session_factory: sessionmaker[Session], status: ScanExecutionStatus
) -> None:
    scan = save_scan(session_factory, "doomed", status)

    with session_factory() as db, pytest.raises(TargetInUseError):
        PostgresTargetStore(db).delete("doomed")

    with session_factory() as db:
        assert db.get(RepositoryTargetRecord, (TEST_WORKSPACE_ID, "doomed")) is not None
        assert db.get(ScanJobRecord, scan.job.id) is not None


def test_delete_missing_target_raises(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db, pytest.raises(TargetNotFoundError):
        PostgresTargetStore(db).delete("missing")
