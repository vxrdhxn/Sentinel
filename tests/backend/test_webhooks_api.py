"""Webhooks API and scan notifications (#150), on SQLite. No network access."""

import socket
from collections.abc import Iterator
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.webhooks import MAX_WEBHOOKS, get_webhook_sender
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.webhook import Webhook
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.store import ScanRecord
from backend.app.webhooks.delivery import WebhookSender
from backend.app.webhooks.notifier import WebhookNotifier

HOOKS = "/api/v1/webhooks"
BODY = {"name": "Chat", "url": "https://hooks.example.com/sentinel", "events": ["scan.completed"]}


def public_resolver(host, port, type=socket.SOCK_STREAM):  # type: ignore[no-untyped-def]  # noqa: A002
    return [(socket.AF_INET, type, 6, "", ("93.184.216.34", port))]


class Receiver:
    """Stands in for the webhook's server."""

    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status)

    def sender(self) -> WebhookSender:
        return WebhookSender(resolver=public_resolver, transport=httpx.MockTransport(self))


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
def receiver() -> Receiver:
    return Receiver()


@pytest.fixture
def client(session_factory, receiver, admin_user) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_webhook_sender] = receiver.sender
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_webhook_sender, None)


# --- API ------------------------------------------------------------------------------


def test_create_returns_the_secret_once(client: TestClient) -> None:
    created = client.post(HOOKS, json={**BODY, "events": ["scan.failed", "scan.completed"]})

    assert created.status_code == 201
    body = created.json()
    assert body["secret"].startswith("whsec_")
    assert body["events"] == ["scan.completed", "scan.failed"]
    assert body["enabled"] is True
    assert body["last_delivery_at"] is None
    [listed] = client.get(HOOKS).json()["items"]
    assert "secret" not in listed
    assert listed["id"] == body["id"]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"url": "http://hooks.example.com/x"}, "url"),
        ({"url": "https://169.254.169.254/latest"}, "url"),
        ({"url": "https://localhost:8000/x"}, "url"),
        ({"events": []}, "events"),
        ({"events": ["finding.created"]}, "events"),
        ({"name": "  "}, "name"),
    ],
)
def test_invalid_webhook_returns_422(client: TestClient, changes: dict, field: str) -> None:
    response = client.post(HOOKS, json={**BODY, **changes})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:2] == ["body", field]


def test_update_and_delete(client: TestClient) -> None:
    webhook_id = client.post(HOOKS, json=BODY).json()["id"]

    updated = client.patch(
        f"{HOOKS}/{webhook_id}", json={"enabled": False, "events": ["scan.failed"]}
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False
    assert updated.json()["events"] == ["scan.failed"]
    assert (
        client.patch(f"{HOOKS}/{webhook_id}", json={"url": "https://10.0.0.1/"}).status_code == 422
    )

    assert client.delete(f"{HOOKS}/{webhook_id}").status_code == 204
    assert client.delete(f"{HOOKS}/{webhook_id}").status_code == 404
    assert client.get(HOOKS).json()["items"] == []


def test_send_test_records_the_result(client: TestClient, receiver: Receiver) -> None:
    webhook_id = client.post(HOOKS, json={**BODY, "enabled": False}).json()["id"]

    tested = client.post(f"{HOOKS}/{webhook_id}/test")

    assert tested.status_code == 200
    assert tested.json()["last_status_code"] == 200
    assert tested.json()["last_error"] is None
    assert tested.json()["last_delivery_at"] is not None
    [request] = receiver.requests
    assert request.headers["x-sentinel-event"] == "ping"


def test_failed_test_delivery_is_recorded(client: TestClient, receiver: Receiver) -> None:
    receiver.status = 503
    webhook_id = client.post(HOOKS, json=BODY).json()["id"]

    tested = client.post(f"{HOOKS}/{webhook_id}/test").json()

    assert tested["last_status_code"] == 503
    assert tested["last_error"] == "the webhook responded with HTTP 503"


def test_webhook_limit(client: TestClient) -> None:
    for index in range(MAX_WEBHOOKS):
        assert client.post(HOOKS, json={**BODY, "name": f"hook {index}"}).status_code == 201

    assert client.post(HOOKS, json=BODY).status_code == 409


# --- notifications --------------------------------------------------------------------


def scan(status: ScanExecutionStatus) -> ScanRecord:
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    job = ScanJob(target_id="payments-service", created_at=now)
    finished = {
        ScanExecutionStatus.COMPLETED: {"completed_at": now, "finding_count": 3},
        ScanExecutionStatus.FAILED: {"failed_at": now, "error": "scanner timed out"},
        ScanExecutionStatus.CANCELLED: {"cancelled_at": now},
    }[status]
    execution = ScanExecution(scan_id=job.id, status=status, started_at=now, **finished)
    return ScanRecord(job=job, execution=execution)


def add_webhook(session_factory, name: str, events: str, enabled: bool = True) -> None:  # type: ignore[no-untyped-def]
    now = datetime.now(UTC)
    with session_factory() as db:
        db.add(
            Webhook(
                name=name,
                url=f"https://hooks.example.com/{name}",
                secret=f"whsec_{name}",
                events=events,
                enabled=enabled,
                created_at=now,
                updated_at=now,
            )
        )
        db.commit()


def test_completed_scan_is_sent_to_subscribed_enabled_webhooks(session_factory) -> None:  # type: ignore[no-untyped-def]
    receiver = Receiver()
    add_webhook(session_factory, "both", "scan.completed,scan.failed")
    add_webhook(session_factory, "failures", "scan.failed")
    add_webhook(session_factory, "off", "scan.completed", enabled=False)
    record = scan(ScanExecutionStatus.COMPLETED)

    WebhookNotifier(session_factory, receiver.sender()).scan_finished(record)

    [request] = receiver.requests
    assert request.headers["host"] == "hooks.example.com"
    assert request.url.raw_path == b"/both"
    payload = request.read().decode()
    assert '"event":"scan.completed"' in payload
    assert f'"id":"{record.job.id}"' in payload
    assert '"finding_count":3' in payload
    with session_factory() as db:
        delivered = {hook.name: hook.last_status_code for hook in db.scalars(select(Webhook))}
    assert delivered == {"both": 200, "failures": None, "off": None}


def test_failed_scan_event(session_factory) -> None:  # type: ignore[no-untyped-def]
    receiver = Receiver()
    add_webhook(session_factory, "failures", "scan.failed")

    WebhookNotifier(session_factory, receiver.sender()).scan_finished(
        scan(ScanExecutionStatus.FAILED)
    )

    [request] = receiver.requests
    assert request.headers["x-sentinel-event"] == "scan.failed"
    assert '"error":"scanner timed out"' in request.read().decode()


def test_cancelled_scans_are_not_sent(session_factory) -> None:  # type: ignore[no-untyped-def]
    receiver = Receiver()
    add_webhook(session_factory, "both", "scan.completed,scan.failed")

    WebhookNotifier(session_factory, receiver.sender()).scan_finished(
        scan(ScanExecutionStatus.CANCELLED)
    )

    assert receiver.requests == []


def test_notifier_never_raises(caplog) -> None:  # type: ignore[no-untyped-def]
    def broken_session() -> Session:
        raise RuntimeError("database down")

    WebhookNotifier(broken_session, Receiver().sender()).scan_finished(
        scan(ScanExecutionStatus.COMPLETED)
    )

    assert "Notifying webhooks about scan" in caplog.text
