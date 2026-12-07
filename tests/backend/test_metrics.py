"""Prometheus metrics (#138)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import settings
from backend.app.main import app
from backend.app.metrics import FindingsCollector, registry
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret, SecretType
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.service import ScanService
from backend.app.scans.store import ScanRecord

client = TestClient(app)


def sample(name: str, labels: dict[str, str]) -> float:
    return registry.get_sample_value(name, labels) or 0.0


def test_metrics_endpoint_serves_prometheus_text() -> None:
    client.get("/health")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "sentinel_http_requests_total" in response.text
    assert "sentinel_http_request_duration_seconds_bucket" in response.text


def test_requests_are_labelled_by_route_template() -> None:
    labels = {
        "method": "GET",
        "route": "/api/v1/findings/{finding_id}",
        "status": "401",
    }
    before = sample("sentinel_http_requests_total", labels)

    client.get("/api/v1/findings/00000000-0000-0000-0000-000000000001")
    client.get("/api/v1/findings/00000000-0000-0000-0000-000000000002")

    assert sample("sentinel_http_requests_total", labels) == before + 2


def test_unmatched_paths_share_one_label() -> None:
    labels = {"method": "GET", "route": "<unmatched>", "status": "404"}
    before = sample("sentinel_http_requests_total", labels)

    client.get("/does-not-exist/abc")
    client.get("/does-not-exist/xyz")

    assert sample("sentinel_http_requests_total", labels) == before + 2


def test_scrapes_are_not_counted() -> None:
    client.get("/metrics")

    assert "/metrics" not in {
        sample_.labels.get("route")
        for metric in registry.collect()
        for sample_ in metric.samples
        if sample_.name == "sentinel_http_requests_total"
    }


def test_metrics_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "metrics_enabled", False)

    assert client.get("/metrics").status_code == 404


def test_token_is_required_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "metrics_token", SecretStr("scrape-me"))

    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get("/metrics", headers={"Authorization": "Bearer scrape-me"})
    assert ok.status_code == 200


class _Store:
    def save_if_status(self, record, expected):  # type: ignore[no-untyped-def]
        return True


def test_finished_scans_are_counted_with_duration() -> None:
    started = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    job = ScanJob(target_id="repo", status=ScanExecutionStatus.COMPLETED)
    record = ScanRecord(
        job=job,
        execution=ScanExecution(
            scan_id=job.id,
            status=ScanExecutionStatus.COMPLETED,
            started_at=started,
            completed_at=started + timedelta(seconds=42),
        ),
    )
    before = sample("sentinel_scans_total", {"status": "completed"})
    before_sum = sample("sentinel_scan_duration_seconds_sum", {"status": "completed"})

    ScanService._record_metrics(record)

    assert sample("sentinel_scans_total", {"status": "completed"}) == before + 1
    assert sample("sentinel_scan_duration_seconds_sum", {"status": "completed"}) == before_sum + 42


def test_findings_are_counted_from_the_database(postgres_engine) -> None:  # type: ignore[no-untyped-def]
    factory = sessionmaker(bind=postgres_engine)
    with factory() as db:
        for index, (severity, status) in enumerate(
            [
                (Severity.HIGH, FindingStatus.DISCOVERED),
                (Severity.HIGH, FindingStatus.DISCOVERED),
                (Severity.LOW, FindingStatus.REMEDIATED),
            ]
        ):
            secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{index}")
            db.add(secret)
            db.flush()
            db.add(
                Finding(
                    secret_id=secret.id,
                    source=FindingSource.GIT,
                    repository="repo",
                    confidence=0.9,
                    severity=severity,
                    status=status,
                )
            )
        db.commit()

    [family] = FindingsCollector(factory).collect()

    values = {tuple(s.labels.values()): s.value for s in family.samples}
    assert values == {("high", "discovered"): 2, ("low", "remediated"): 1}


def test_database_errors_do_not_break_the_scrape() -> None:
    def broken() -> Session:
        raise RuntimeError("database down")

    assert list(FindingsCollector(broken).collect()) == []  # type: ignore[arg-type]
