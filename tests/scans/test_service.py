from datetime import UTC, datetime
from uuid import uuid4

import pytest

from backend.app.risk.models import ExposureLevel, RiskSource
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.orchestrator import ScanOrchestrator, ScanRequest
from backend.app.scans.service import (
    GENERIC_SCAN_ERROR,
    ScanNotFoundError,
    ScanService,
    StartScanCommand,
)
from backend.app.scans.store import InMemoryScanStore, ScanRecord

SECRET_VALUE = "AKIAIOSFODNN7EXAMPLE-super-secret"
FIXED_NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def make_result(location: str = "config.py:10") -> ScanResult:
    return ScanResult(
        secret_type=RawSecretType.AWS_KEY,
        source="org/repo",
        location=location,
        confidence=1.0,
        metadata=ScannerMetadata(scanner_name="fake", detection_method="rule-x"),
    )


class FakeScanner:
    def __init__(self, results: list[ScanResult] | None = None) -> None:
        self.results = results or []
        self.calls: list[ScanInput] = []

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.calls.append(scan_input)
        return list(self.results)


class FailingScanner:
    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        raise RuntimeError(f"gitleaks leaked {SECRET_VALUE}")


class ExplodingOrchestrator:
    def run(self, request: ScanRequest) -> None:
        raise KeyError(SECRET_VALUE)


def make_command(**overrides: object) -> StartScanCommand:
    values: dict[str, object] = {"target_id": "org/repo", "repository_path": "/repos/org/repo"}
    values.update(overrides)
    return StartScanCommand(**values)


def make_service(scanner=None, store=None) -> tuple[ScanService, InMemoryScanStore]:
    store = store or InMemoryScanStore()
    service = ScanService(
        orchestrator=ScanOrchestrator(scanner or FakeScanner()),
        store=store,
        clock=lambda: FIXED_NOW,
    )
    return service, store


def test_create_scan_registers_pending_scan() -> None:
    service, store = make_service()

    record = service.create_scan(make_command())

    assert record.job.target_id == "org/repo"
    assert record.execution.scan_id == record.job.id
    assert record.execution.status == ScanExecutionStatus.PENDING
    assert store.get(record.job.id) == record


def test_create_scan_does_not_run_scanner() -> None:
    scanner = FakeScanner()
    service, _ = make_service(scanner)

    service.create_scan(make_command())

    assert scanner.calls == []


def test_execute_scan_completes_with_finding_count() -> None:
    service, store = make_service(FakeScanner([make_result("a.py:1"), make_result("b.py:2")]))
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.COMPLETED
    assert result.job.status == ScanExecutionStatus.COMPLETED
    assert result.execution.finding_count == 2
    assert result.execution.started_at == FIXED_NOW
    assert result.execution.completed_at == FIXED_NOW
    assert result.execution.failed_at is None
    assert result.execution.error is None
    assert store.get(record.job.id) == result


def test_execute_scan_with_no_findings() -> None:
    service, _ = make_service(FakeScanner([]))
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.COMPLETED
    assert result.execution.finding_count == 0


def test_execute_scan_passes_command_to_scanner() -> None:
    scanner = FakeScanner()
    service, _ = make_service(scanner)
    command = make_command(scan_history=True)
    record = service.create_scan(command)

    service.execute_scan(record.job.id, command)

    [scan_input] = scanner.calls
    assert scan_input.target_id == "org/repo"
    assert scan_input.extra == {"repository_path": "/repos/org/repo", "scan_history": True}


def test_execute_scan_passes_risk_context_to_orchestrator() -> None:
    captured: list[ScanRequest] = []

    class RecordingOrchestrator(ScanOrchestrator):
        def run(self, request: ScanRequest):
            captured.append(request)
            return super().run(request)

    store = InMemoryScanStore()
    service = ScanService(RecordingOrchestrator(FakeScanner()), store)
    command = make_command(
        source=RiskSource.CICD,
        exposure=ExposureLevel.PUBLIC,
        high_impact_resource=True,
    )
    record = service.create_scan(command)

    service.execute_scan(record.job.id, command)

    [request] = captured
    assert request.source == RiskSource.CICD
    assert request.exposure == ExposureLevel.PUBLIC
    assert request.high_impact_resource is True


def test_execute_scan_records_scanner_failure_without_raising() -> None:
    service, store = make_service(FailingScanner())
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.FAILED
    assert result.job.status == ScanExecutionStatus.FAILED
    assert result.execution.failed_at == FIXED_NOW
    assert result.execution.completed_at is None
    assert result.execution.error == "scanner execution failed"
    assert store.get(record.job.id) == result


def test_execute_scan_records_unexpected_failure_generically() -> None:
    store = InMemoryScanStore()
    service = ScanService(ExplodingOrchestrator(), store)  # type: ignore[arg-type]
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.FAILED
    assert result.execution.error == GENERIC_SCAN_ERROR


def test_failure_does_not_expose_secret_material(caplog: pytest.LogCaptureFixture) -> None:
    service, _ = make_service(FailingScanner())
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert SECRET_VALUE not in result.model_dump_json()
    assert SECRET_VALUE not in caplog.text


def test_execute_scan_unknown_id_raises_not_found() -> None:
    service, _ = make_service()

    with pytest.raises(ScanNotFoundError):
        service.execute_scan(uuid4(), make_command())


def test_get_scan_unknown_id_raises_not_found() -> None:
    service, _ = make_service()

    with pytest.raises(ScanNotFoundError):
        service.get_scan(uuid4())


def test_store_returns_copies() -> None:
    service, store = make_service()
    record = service.create_scan(make_command())

    fetched = store.get(record.job.id)
    assert fetched is not None
    fetched.execution.finding_count = 99

    assert store.get(record.job.id) == record


def test_store_get_missing_returns_none() -> None:
    assert InMemoryScanStore().get(uuid4()) is None


def test_store_save_overwrites_by_scan_id() -> None:
    service, store = make_service()
    record = service.create_scan(make_command())
    updated = ScanRecord(
        job=record.job,
        execution=record.execution.model_copy(update={"finding_count": 3}),
    )

    store.save(updated)

    assert store.get(record.job.id) == updated
