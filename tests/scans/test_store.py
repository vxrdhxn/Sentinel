from datetime import UTC, datetime, timedelta
from uuid import UUID

from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.store import InMemoryScanStore, ScanRecord

BASE_TIME = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)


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


def ids(records: list[ScanRecord]) -> list[UUID]:
    return [record.job.id for record in records]


def test_list_empty_store() -> None:
    assert InMemoryScanStore().list(limit=10) == ([], 0)


def test_list_returns_newest_first() -> None:
    store = InMemoryScanStore()
    old, new, middle = make_record(minutes=0), make_record(minutes=2), make_record(minutes=1)
    for record in (old, new, middle):
        store.save(record)

    items, total = store.list(limit=10)

    assert ids(items) == [new.job.id, middle.job.id, old.job.id]
    assert total == 3


def test_list_breaks_timestamp_ties_by_insertion_order() -> None:
    store = InMemoryScanStore()
    first, second = make_record(), make_record()
    store.save(first)
    store.save(second)

    items, _ = store.list(limit=10)

    assert ids(items) == [second.job.id, first.job.id]


def test_list_resaving_a_scan_keeps_its_position() -> None:
    store = InMemoryScanStore()
    first, second = make_record(), make_record()
    store.save(first)
    store.save(second)
    store.save(
        ScanRecord(
            job=first.job,
            execution=first.execution.model_copy(update={"finding_count": 3}),
        )
    )

    items, _ = store.list(limit=10)

    assert ids(items) == [second.job.id, first.job.id]


def test_list_filters_by_target_and_status() -> None:
    store = InMemoryScanStore()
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


def test_list_paginates_and_reports_total() -> None:
    store = InMemoryScanStore()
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


def test_list_returns_copies() -> None:
    store = InMemoryScanStore()
    record = make_record()
    store.save(record)

    [listed], _ = store.list(limit=1)
    listed.execution.finding_count = 99

    assert store.get(record.job.id) == record
