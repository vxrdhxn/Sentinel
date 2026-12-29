"""End to end: a platform webhook starts a branch scan, which reports a commit status."""

import hashlib
import hmac
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from backend.app import database
from backend.app.api.v1.integrations import get_check_reporter, get_event_scan_service
from backend.app.config import settings
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.integrations.service import CompositeNotifier, PlatformCheckReporter
from backend.app.integrations.statuses import StatusReporter
from backend.app.main import app
from backend.app.models.finding import Finding
from backend.app.models.platform_check import PlatformCheck
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.configuration import ScannerRegistry
from backend.app.scans.orchestrator import ScanOrchestrator
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.service import ScanService

SECRET = "webhook-secret-for-tests"
SHA = "d" * 40
EVENTS = "/api/v1/integrations/github/events"


class FakeScanner:
    def __init__(self) -> None:
        self.results: list[ScanResult] = []
        self.calls: list[ScanInput] = []

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.calls.append(scan_input)
        return list(self.results)


class FakePolicy:
    def check(self, url: str) -> None:
        return None


class FakeCloner:
    """Records what would be cloned and hands the scanner an empty directory."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.policy = FakePolicy()
        self.branches: list[str | None] = []

    @contextmanager
    def clone(self, url: str, *, branch: str | None = None, all_branches: bool = False):  # type: ignore[no-untyped-def]
        self.branches.append(branch)
        yield self.path


class Platform:
    """What the fake GitHub API received."""

    def __init__(self) -> None:
        self.statuses: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.statuses.append({"url": str(request.url), **json.loads(request.content)})
        return httpx.Response(201)


@pytest.fixture
def platform() -> Platform:
    return Platform()


@pytest.fixture
def scanner() -> FakeScanner:
    return FakeScanner()


@pytest.fixture
def cloner(tmp_path: Path) -> FakeCloner:
    return FakeCloner(tmp_path)


@pytest.fixture
def client(postgres_engine, platform, scanner, cloner, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "github_webhook_secret", SecretStr(SECRET))
    monkeypatch.setattr(settings, "github_token", SecretStr("gh-token"))
    monkeypatch.setattr(settings, "public_url", "https://sentinel.example.com/")
    with database.SessionLocal() as db:
        db.add(
            RepositoryTargetRecord(
                id="app", provider="github", url="https://github.com/acme/app.git"
            )
        )
        db.commit()

    reporter = PlatformCheckReporter(
        database.SessionLocal, reporter=StatusReporter(transport=httpx.MockTransport(platform))
    )

    def service() -> ScanService:
        return ScanService(
            orchestrator=ScanOrchestrator(
                registry=ScannerRegistry({"git": lambda: scanner}), cloner=cloner
            ),
            store=PostgresScanStore(database.SessionLocal),
            recorder=SessionFindingRecorder(database.SessionLocal),
            notifier=CompositeNotifier(reporter),
        )

    app.dependency_overrides[get_event_scan_service] = service
    app.dependency_overrides[get_check_reporter] = lambda: reporter
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_event_scan_service, None)
        app.dependency_overrides.pop(get_check_reporter, None)


def send(client: TestClient, event: str, payload: dict, secret: str = SECRET):  # type: ignore[no-untyped-def]
    data = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()
    return client.post(
        EVENTS,
        content=data,
        headers={"X-GitHub-Event": event, "X-Hub-Signature-256": signature},
    )


def pull_request(repo: str = "https://github.com/acme/app.git") -> dict:
    return {
        "action": "opened",
        "repository": {"clone_url": repo},
        "pull_request": {
            "number": 5,
            "head": {"ref": "add-config", "sha": SHA, "repo": {"full_name": "acme/app"}},
            "base": {"ref": "main", "repo": {"full_name": "acme/app"}},
        },
    }


def finding(location: str, rule: str = "aws-access-key") -> ScanResult:
    return ScanResult(
        secret_type=RawSecretType.AWS_KEY,
        source="app",
        location=location,
        confidence=1.0,
        metadata=ScannerMetadata(scanner_name="gitleaks", detection_method=rule),
    )


@pytest.mark.usefixtures("admin_user")
def test_a_pull_request_with_a_secret_fails_its_check(
    client: TestClient, platform: Platform, scanner: FakeScanner, cloner: FakeCloner
) -> None:
    scanner.results = [finding(".github/workflows/deploy.yml:4")]

    response = send(client, "pull_request", pull_request())

    assert response.status_code == 202
    scan_id = response.json()["scan_id"]
    assert response.json()["status"] == "scanning"
    assert cloner.branches == ["add-config"]
    pending, final = platform.statuses
    assert pending["state"] == "pending"
    assert final["url"] == f"https://api.github.com/repos/acme/app/statuses/{SHA}"
    assert final["state"] == "failure"
    assert final["description"] == "1 open secret of high severity or above"
    assert final["target_url"] == f"https://sentinel.example.com/scans/{scan_id}"

    check = client.get(f"/api/v1/scans/{scan_id}/platform-check")
    assert check.status_code == 200
    assert check.json()["pull_request"] == 5
    assert check.json()["state"] == "failure"
    assert check.json()["report_error"] is None


def test_a_clean_push_passes(client: TestClient, platform: Platform) -> None:
    payload = {
        "ref": "refs/heads/main",
        "after": SHA,
        "repository": {"clone_url": "https://github.com/acme/app.git"},
    }

    assert send(client, "push", payload).status_code == 202

    assert platform.statuses[-1]["state"] == "success"
    assert platform.statuses[-1]["description"] == "No secrets found"


def test_low_severity_findings_do_not_fail_the_check(
    client: TestClient, platform: Platform, scanner: FakeScanner
) -> None:
    # A generic rule in a test file: low confidence, low risk.
    result = finding("tests/fixtures/sample.py:3", rule="generic-api-key").model_copy(
        update={"secret_type": RawSecretType.UNKNOWN, "confidence": 0.1}
    )
    scanner.results = [result]

    send(client, "pull_request", pull_request())

    assert platform.statuses[-1]["state"] == "success"
    assert "(1 lower)" in platform.statuses[-1]["description"]


def test_a_branch_scan_does_not_verify_the_default_branch(
    client: TestClient, scanner: FakeScanner
) -> None:
    send(client, "pull_request", pull_request())
    with database.SessionLocal() as db:
        assert db.scalars(select(Finding)).all() == []
        [check] = db.scalars(select(PlatformCheck)).all()
        assert check.branch == "add-config"


def test_a_wrong_signature_is_refused(client: TestClient, platform: Platform) -> None:
    response = send(client, "pull_request", pull_request(), secret="not-the-secret")

    assert response.status_code == 401
    assert platform.statuses == []


def test_an_unknown_repository_is_ignored(client: TestClient, platform: Platform) -> None:
    response = send(client, "pull_request", pull_request("https://github.com/acme/other.git"))

    assert response.status_code == 202
    assert response.json() == {
        "status": "ignored",
        "reason": "no registered target for this repository",
        "scan_id": None,
    }
    assert platform.statuses == []


def test_ping_is_answered(client: TestClient) -> None:
    assert send(client, "ping", {"zen": "Keep it logically awesome."}).json()["status"] == "pong"


def test_an_unconfigured_platform_is_not_found(client: TestClient) -> None:
    response = client.post(
        "/api/v1/integrations/gitlab/events", content=b"{}", headers={"X-Gitlab-Token": "x"}
    )

    assert response.status_code == 404


@pytest.mark.usefixtures("admin_user")
def test_scans_without_a_platform_event_have_no_check(client: TestClient) -> None:
    from uuid import uuid4

    response = client.get(f"/api/v1/scans/{uuid4()}/platform-check")

    assert response.status_code == 404
