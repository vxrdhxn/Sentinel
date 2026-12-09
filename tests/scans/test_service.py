import functools
from datetime import UTC, datetime
from pathlib import Path
from threading import BoundedSemaphore
from uuid import UUID, uuid4

import pytest

from backend.app.findings.persistence import FindingPersistenceError
from backend.app.risk.models import ExposureLevel
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.configuration import ScanConfiguration, ScannerRegistry
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.orchestrator import ScanOrchestrator
from backend.app.scans.service import (
    GENERIC_SCAN_ERROR,
    PERSISTENCE_ERROR,
    InvalidScanRequestError,
    ScanFilters,
    ScanNotCancellableError,
    ScanNotFoundError,
    ScanService,
    StartScanCommand,
)
from backend.app.scans.store import InMemoryScanStore, ScanRecord
from backend.app.targets.models import RepositoryProvider, RepositoryTarget

SECRET_VALUE = "AKIAIOSFODNN7EXAMPLE-super-secret"
FIXED_NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
REPOSITORY_PATH = "/repos/org/repo"


def make_result(location: str = "config.py:10") -> ScanResult:
    return ScanResult(
        secret_type=RawSecretType.AWS_KEY,
        source="repo",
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


class RecordingRecorder:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.batches: list[list] = []
        self.target_ids: list[str | None] = []
        self.scan_ids: list[UUID | None] = []
        self.complete: list[bool] = []

    def record(self, items, *, target_id=None, scan_id=None, complete=True, source=None):  # type: ignore[no-untyped-def]
        batch = list(items)
        if self.error is not None:
            raise self.error
        self.batches.append(batch)
        self.target_ids.append(target_id)
        self.scan_ids.append(scan_id)
        self.complete.append(complete)
        return batch


class ExplodingOrchestrator(ScanOrchestrator):
    def run_configured(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        raise KeyError(SECRET_VALUE)


def make_target(**overrides: object) -> RepositoryTarget:
    values: dict[str, object] = {
        "id": "repo",
        "provider": RepositoryProvider.GENERIC_GIT,
        "url": REPOSITORY_PATH,
    }
    values.update(overrides)
    return RepositoryTarget(**values)


def make_command(**overrides: object) -> StartScanCommand:
    values: dict[str, object] = {
        "target": make_target(),
        "configuration": ScanConfiguration(target_id="repo", scanners=["fake"]),
    }
    values.update(overrides)
    return StartScanCommand(**values)


def make_service(
    scanner=None,
    store=None,
    recorder=None,
    orchestrator_cls=ScanOrchestrator,
    notifier=None,
) -> tuple[ScanService, InMemoryScanStore]:
    store = store or InMemoryScanStore()
    scanner = scanner or FakeScanner()
    registry = ScannerRegistry({"fake": lambda: scanner})
    service = ScanService(
        orchestrator=orchestrator_cls(
            registry=registry,
            allowed_base_dirs=[Path(REPOSITORY_PATH).parent],
        ),
        store=store,
        recorder=recorder,
        clock=lambda: FIXED_NOW,
        notifier=notifier,
    )
    return service, store


def test_create_scan_registers_pending_scan() -> None:
    service, store = make_service()

    record = service.create_scan(make_command())

    assert record.job.target_id == "repo"
    assert record.execution.scan_id == record.job.id
    assert record.execution.status == ScanExecutionStatus.PENDING
    assert store.get(record.job.id) == record


def test_create_scan_does_not_run_scanner() -> None:
    scanner = FakeScanner()
    service, _ = make_service(scanner)

    service.create_scan(make_command())

    assert scanner.calls == []


def test_create_scan_rejects_unknown_scanner() -> None:
    service, store = make_service()
    command = make_command(configuration=ScanConfiguration(target_id="repo", scanners=["nope"]))

    with pytest.raises(InvalidScanRequestError, match="unknown scanner"):
        service.create_scan(command)


def test_create_scan_rejects_configuration_for_other_target() -> None:
    service, _ = make_service()
    command = make_command(configuration=ScanConfiguration(target_id="other", scanners=["fake"]))

    with pytest.raises(InvalidScanRequestError, match="does not belong"):
        service.create_scan(command)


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


def test_execute_scan_builds_scan_input_from_target_and_options() -> None:
    scanner = FakeScanner()
    service, _ = make_service(scanner)
    command = make_command(
        target=make_target(default_branch="main"),
        configuration=ScanConfiguration(
            target_id="repo", scanners=["fake"], options={"scan_history": True}
        ),
    )
    record = service.create_scan(command)

    service.execute_scan(record.job.id, command)

    [scan_input] = scanner.calls
    assert scan_input.target_id == "repo"
    assert scan_input.extra == {
        "repository_url": REPOSITORY_PATH,
        "repository_path": REPOSITORY_PATH,
        "scan_history": True,
        "default_branch": "main",
    }


def test_execute_scan_records_scored_findings() -> None:
    recorder = RecordingRecorder()
    service, _ = make_service(FakeScanner([make_result("a.py:1")]), recorder=recorder)
    command = make_command(exposure=ExposureLevel.PUBLIC, high_impact_resource=True)
    record = service.create_scan(command)

    service.execute_scan(record.job.id, command)

    [[(finding, risk)]] = recorder.batches
    assert finding.location == "a.py:1"
    assert finding.source == "repo"
    assert risk.score > 0
    assert recorder.scan_ids == [record.job.id]


def test_execute_scan_records_even_when_there_are_no_findings() -> None:
    recorder = RecordingRecorder()
    service, _ = make_service(FakeScanner([]), recorder=recorder)
    record = service.create_scan(make_command())

    service.execute_scan(record.job.id, make_command())

    assert recorder.batches == [[]]


def test_execute_scan_reports_complete_results_for_verification() -> None:
    recorder = RecordingRecorder()
    service, _ = make_service(FakeScanner([make_result()]), recorder=recorder)
    record = service.create_scan(make_command())

    service.execute_scan(record.job.id, make_command())

    assert recorder.complete == [True]


def test_execute_scan_marks_truncated_results_incomplete() -> None:
    # Findings beyond the limit were dropped, so absent findings may still be present.
    recorder = RecordingRecorder()
    results = [make_result("a.py:1"), make_result("b.py:2")]
    service, _ = make_service(
        FakeScanner(results),
        recorder=recorder,
        orchestrator_cls=functools.partial(ScanOrchestrator, max_findings=1),
    )
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.finding_count == 1
    assert recorder.complete == [False]


def test_execute_scan_passes_risk_context() -> None:
    public_recorder, internal_recorder = RecordingRecorder(), RecordingRecorder()
    results = [make_result()]

    for recorder, command in (
        (public_recorder, make_command(exposure=ExposureLevel.PUBLIC, high_impact_resource=True)),
        (internal_recorder, make_command()),
    ):
        service, _ = make_service(FakeScanner(results), recorder=recorder)
        record = service.create_scan(command)
        service.execute_scan(record.job.id, command)

    [[(_, public_risk)]] = public_recorder.batches
    [[(_, internal_risk)]] = internal_recorder.batches
    assert public_risk.score > internal_risk.score


def test_execute_scan_fails_when_persistence_fails(caplog: pytest.LogCaptureFixture) -> None:
    recorder = RecordingRecorder(error=FindingPersistenceError("failed to persist findings"))
    service, store = make_service(FakeScanner([make_result()]), recorder=recorder)
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.FAILED
    assert result.execution.error == PERSISTENCE_ERROR
    assert result.execution.completed_at is None
    assert store.get(record.job.id) == result


def test_execute_scan_records_scanner_failure_without_raising() -> None:
    recorder = RecordingRecorder()
    service, store = make_service(FailingScanner(), recorder=recorder)
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.FAILED
    assert result.job.status == ScanExecutionStatus.FAILED
    assert result.execution.failed_at == FIXED_NOW
    assert result.execution.completed_at is None
    assert result.execution.error == "scanner execution failed"
    assert store.get(record.job.id) == result
    assert recorder.batches == []


def test_execute_scan_records_unexpected_failure_generically() -> None:
    service, _ = make_service(orchestrator_cls=ExplodingOrchestrator)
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


def test_execute_scan_fails_when_concurrency_limit_is_reached() -> None:
    semaphore = BoundedSemaphore(1)
    service, store = make_service()
    service._semaphore = semaphore
    record = service.create_scan(make_command())

    assert semaphore.acquire(blocking=False)
    try:
        result = service.execute_scan(record.job.id, make_command())
    finally:
        semaphore.release()

    assert result.execution.status == ScanExecutionStatus.FAILED
    assert result.execution.error == "maximum concurrent scans reached"
    assert store.get(record.job.id) == result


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


def test_create_scan_records_creation_time() -> None:
    service, _ = make_service()

    record = service.create_scan(make_command())

    assert record.job.created_at == FIXED_NOW


def test_list_scans_returns_page_newest_first() -> None:
    service, _ = make_service()
    first = service.create_scan(make_command())
    second = service.create_scan(make_command())
    third = service.create_scan(make_command())

    page = service.list_scans(limit=2, offset=0)

    assert [record.job.id for record in page.items] == [third.job.id, second.job.id]
    assert (page.total, page.limit, page.offset) == (3, 2, 0)
    assert [record.job.id for record in service.list_scans(limit=2, offset=2).items] == [
        first.job.id
    ]


def test_list_scans_applies_filters() -> None:
    service, _ = make_service(FailingScanner())
    failed = service.create_scan(make_command())
    service.execute_scan(failed.job.id, make_command())
    service.create_scan(make_command())

    page = service.list_scans(ScanFilters(status=ScanExecutionStatus.FAILED))

    assert [record.job.id for record in page.items] == [failed.job.id]
    assert page.total == 1
    assert service.list_scans(ScanFilters(target_id="other")).total == 0


class CancellingScanner:
    """Cancels its own scan while "running", like a user clicking cancel mid-scan."""

    def __init__(self) -> None:
        self.service: ScanService | None = None
        self.scan_id: UUID | None = None

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        assert self.service is not None and self.scan_id is not None
        self.service.cancel_scan(self.scan_id)
        return [make_result()]


def test_cancel_pending_scan() -> None:
    service, store = make_service()
    record = service.create_scan(make_command())

    cancelled = service.cancel_scan(record.job.id)

    assert cancelled.execution.status == ScanExecutionStatus.CANCELLED
    assert cancelled.job.status == ScanExecutionStatus.CANCELLED
    assert cancelled.execution.cancelled_at == FIXED_NOW
    assert store.get(record.job.id) == cancelled


def test_cancelled_pending_scan_never_runs() -> None:
    scanner = FakeScanner([make_result()])
    recorder = RecordingRecorder()
    service, _ = make_service(scanner, recorder=recorder)
    record = service.create_scan(make_command())
    service.cancel_scan(record.job.id)

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.CANCELLED
    assert scanner.calls == []
    assert recorder.batches == []


def test_cancel_running_scan_discards_results() -> None:
    scanner = CancellingScanner()
    recorder = RecordingRecorder()
    service, store = make_service(scanner, recorder=recorder)
    record = service.create_scan(make_command())
    scanner.service, scanner.scan_id = service, record.job.id

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.CANCELLED
    assert result.execution.started_at == FIXED_NOW
    assert result.execution.completed_at is None
    assert recorder.batches == []
    assert store.get(record.job.id) == result


def test_scan_failure_does_not_overwrite_cancellation() -> None:
    service, store = make_service()
    record = service.create_scan(make_command())
    cancelled = service.cancel_scan(record.job.id)

    # A late failure from the background run must not replace the cancellation.
    result = service._fail(record, "boom")

    assert result == cancelled
    assert store.get(record.job.id) == cancelled


@pytest.mark.parametrize("scanner", [FakeScanner(), FailingScanner()])
def test_cannot_cancel_finished_scan(scanner) -> None:  # type: ignore[no-untyped-def]
    service, _ = make_service(scanner)
    record = service.create_scan(make_command())
    service.execute_scan(record.job.id, make_command())

    with pytest.raises(ScanNotCancellableError, match="already"):
        service.cancel_scan(record.job.id)


def test_cannot_cancel_twice() -> None:
    service, _ = make_service()
    record = service.create_scan(make_command())
    service.cancel_scan(record.job.id)

    with pytest.raises(ScanNotCancellableError, match="already cancelled"):
        service.cancel_scan(record.job.id)


def test_cancel_unknown_scan_raises_not_found() -> None:
    service, _ = make_service()

    with pytest.raises(ScanNotFoundError):
        service.cancel_scan(uuid4())


def test_store_save_if_status_only_saves_matching_status() -> None:
    store = InMemoryScanStore()
    service, _ = make_service(store=store)
    record = service.create_scan(make_command())
    running = ScanRecord(
        job=record.job.model_copy(update={"status": ScanExecutionStatus.RUNNING}),
        execution=record.execution.model_copy(update={"status": ScanExecutionStatus.RUNNING}),
    )

    assert store.save_if_status(running, ScanExecutionStatus.RUNNING) is False
    assert store.get(record.job.id) == record
    assert store.save_if_status(running, ScanExecutionStatus.PENDING) is True
    assert store.get(record.job.id) == running


# --- notifications (#150) -------------------------------------------------------------


class RecordingNotifier:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.finished: list[ScanRecord] = []

    def scan_finished(self, record: ScanRecord) -> None:
        self.finished.append(record)
        if self.error is not None:
            raise self.error


def test_notifier_hears_about_completed_scans() -> None:
    notifier = RecordingNotifier()
    service, store = make_service(FakeScanner([make_result()]), notifier=notifier)
    record = service.create_scan(make_command())

    service.execute_scan(record.job.id, make_command())

    [finished] = notifier.finished
    assert finished.execution.status == ScanExecutionStatus.COMPLETED
    assert finished == store.get(record.job.id)


def test_notifier_hears_about_failed_scans_but_not_cancelled_ones() -> None:
    notifier = RecordingNotifier()
    service, _ = make_service(FailingScanner(), notifier=notifier)
    failed = service.create_scan(make_command())
    cancelled = service.create_scan(make_command())

    service.execute_scan(failed.job.id, make_command())
    service.cancel_scan(cancelled.job.id)

    assert [item.execution.status for item in notifier.finished] == [ScanExecutionStatus.FAILED]


def test_a_failing_notifier_does_not_change_the_scan() -> None:
    notifier = RecordingNotifier(error=RuntimeError("webhook down"))
    service, store = make_service(FakeScanner([make_result()]), notifier=notifier)
    record = service.create_scan(make_command())

    result = service.execute_scan(record.job.id, make_command())

    assert result.execution.status == ScanExecutionStatus.COMPLETED
    assert store.get(record.job.id).execution.status == ScanExecutionStatus.COMPLETED


class FixedAnalyzer:
    def __init__(self, assessment=None, error: Exception | None = None) -> None:  # type: ignore[no-untyped-def]
        self.assessment = assessment
        self.error = error
        self.calls: list[tuple] = []

    def assess(self, target, requested=None):  # type: ignore[no-untyped-def]
        self.calls.append((target.id, requested))
        if self.error is not None:
            raise self.error
        return self.assessment


def run_with_analyzer(analyzer, command=None):  # type: ignore[no-untyped-def]
    recorder = RecordingRecorder()
    service, _ = make_service(scanner=FakeScanner([make_result()]), recorder=recorder)
    service._exposure = analyzer  # noqa: SLF001 - swap the collaborator for this test
    command = command or make_command()
    record = service.execute_scan(service.create_scan(command).job.id, command)
    return record, recorder


def test_detected_exposure_scores_the_findings_and_is_recorded() -> None:
    from backend.app.analysis.exposure import ExposureAssessment, ExposureSource

    analyzer = FixedAnalyzer(
        ExposureAssessment(ExposureLevel.PUBLIC, ExposureSource.DETECTED, "GitHub says public.")
    )

    record, recorder = run_with_analyzer(analyzer)

    assert analyzer.calls == [("repo", None)]
    assert record.execution.exposure == "public"
    assert record.execution.exposure_source == "detected"
    assert record.execution.exposure_reason == "GitHub says public."
    [[(_, risk)]] = recorder.batches
    assert risk.breakdown.exposure == 25.0


def test_the_requested_exposure_is_passed_to_the_analyzer() -> None:
    from backend.app.analysis.exposure import ExposureAnalyzer

    record, _ = run_with_analyzer(
        ExposureAnalyzer(enabled=True), make_command(exposure=ExposureLevel.LOCAL)
    )

    assert (record.execution.exposure, record.execution.exposure_source) == ("local", "requested")


def test_a_failing_analyzer_does_not_fail_the_scan() -> None:
    record, recorder = run_with_analyzer(FixedAnalyzer(error=RuntimeError(SECRET_VALUE)))

    assert record.execution.status is ScanExecutionStatus.COMPLETED
    assert (record.execution.exposure, record.execution.exposure_source) == (
        "internal",
        "default",
    )
    assert SECRET_VALUE not in (record.execution.exposure_reason or "")
    [[(_, risk)]] = recorder.batches
    assert risk.breakdown.exposure == 12.0


def test_a_local_target_is_detected_as_local() -> None:
    from backend.app.analysis.exposure import ExposureAnalyzer

    record, _ = run_with_analyzer(ExposureAnalyzer())

    assert (record.execution.exposure, record.execution.exposure_source) == ("local", "detected")
