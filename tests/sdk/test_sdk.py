"""The Python SDK against the real API (TestClient as its HTTP client), on PostgreSQL."""

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient
from sentinel_sdk import (
    ConfigurationError,
    Conflict,
    Forbidden,
    NotFound,
    ScanFailed,
    ScanTimeout,
    SentinelClient,
    Unauthorized,
    ValidationFailed,
)

from backend.app import database
from backend.app.api.v1.scans import get_scanner_registry
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.main import app
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.configuration import ScannerRegistry
from tests.auth_helpers import bearer, create_user

REPO = "/srv/repos/app"


class FakeScanner:
    def __init__(self) -> None:
        self.results = [
            ScanResult(
                secret_type=RawSecretType.AWS_KEY,
                source="app",
                location=f"config/settings.py:{line}",
                confidence=1.0,
                metadata=ScannerMetadata(scanner_name="fake", detection_method="aws-access-key"),
            )
            for line in range(1, 6)
        ]
        self.fail = False

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        if self.fail:
            raise RuntimeError("boom")
        return list(self.results)


@pytest.fixture
def scanner() -> FakeScanner:
    return FakeScanner()


@pytest.fixture
def api(postgres_engine, scanner, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "scan_allowed_base_dirs", "/srv/repos")
    registry = ScannerRegistry({"git": lambda: scanner})
    app.dependency_overrides[get_scanner_registry] = lambda: registry
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_scanner_registry, None)


def api_key(api: TestClient, role: Role) -> str:
    with database.SessionLocal() as db:
        user = create_user(db, role)
    response = api.post("/api/v1/api-keys", json={"name": "sdk"}, headers=bearer(api, user.email))
    return response.json()["key"]


def sdk(api: TestClient, role: Role = Role.ADMIN) -> SentinelClient:
    return SentinelClient("http://localhost", token=api_key(api, role), http=api)


def test_a_full_workflow(api: TestClient) -> None:
    sentinel = sdk(api)

    assert sentinel.me().role == "admin"
    target = sentinel.targets.create("app", "generic_git", REPO)
    assert [item.id for item in sentinel.targets.list()] == [target.id]

    scan = sentinel.scans.start("app")
    scan = sentinel.scans.wait(scan.id, timeout=5, poll_interval=0)
    assert (scan.status, scan.finding_count, scan.exposure) == ("completed", 5, "local")

    page = sentinel.findings.list(repository="app", limit=2)
    assert (len(page.items), page.total, page.has_more) == (2, 5, True)
    everything = list(sentinel.findings.iter(repository="app"))
    assert len(everything) == 5
    assert everything[0].location.startswith("config/settings.py:")

    finding = sentinel.findings.set_owner(everything[0].id, "payments-team")
    assert finding.owner == "payments-team"
    finding = sentinel.findings.set_status(finding.id, "confirmed", comment="rotating")
    assert finding.status == "confirmed"
    sentinel.findings.add_note(finding.id, "Rotated in vault")
    assert len(sentinel.findings.events(finding.id)) == 3
    assert sentinel.findings.remediation(finding.id)["steps"]
    assert sentinel.findings.summary()["total"] == 5
    assert sentinel.findings.related(finding.id).total == 0

    csv = sentinel.findings.export_csv(status="confirmed")
    assert csv.splitlines()[0].startswith("id,")
    assert len(csv.strip().splitlines()) == 2

    assert sentinel.scans.list(target_id="app").total == 1

    sentinel.request("POST", "/governance/policies/recommended")
    assert len(sentinel.governance.policies()) == 5
    report = sentinel.governance.report()
    assert report["policy_count"] == 5


def test_errors_map_to_exceptions(api: TestClient) -> None:
    sentinel = sdk(api)
    sentinel.targets.create("app", "generic_git", REPO)

    with pytest.raises(NotFound):
        sentinel.targets.get("missing")
    with pytest.raises(Conflict):
        sentinel.targets.create("app", "generic_git", REPO)
    with pytest.raises(ValidationFailed) as invalid:
        sentinel.targets.create("bad id!", "generic_git", REPO)
    assert "id" in invalid.value.field_errors()

    viewer = sdk(api, Role.VIEWER)
    with pytest.raises(Forbidden):
        viewer.targets.create("other", "generic_git", REPO)

    anonymous = SentinelClient("http://localhost", token="snt_not-a-real-key", http=api)
    with pytest.raises(Unauthorized):
        anonymous.me()


def test_wait_reports_failed_scans(api: TestClient, scanner: FakeScanner) -> None:
    sentinel = sdk(api)
    sentinel.targets.create("app", "generic_git", REPO)
    scanner.fail = True

    scan = sentinel.scans.start("app")

    with pytest.raises(ScanFailed) as failed:
        sentinel.scans.wait(scan.id, timeout=5, poll_interval=0)
    assert failed.value.scan.status == "failed"
    assert sentinel.scans.wait(scan.id, raise_on_failure=False).status == "failed"


def test_wait_times_out_while_a_scan_runs() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"scan_id": "s1", "target_id": "app", "status": "running", "finding_count": 0}
        )

    http = httpx.Client(
        base_url="https://sentinel.example.com", transport=httpx.MockTransport(handler)
    )
    sentinel = SentinelClient("https://sentinel.example.com", token="snt_x", http=http)
    naps: list[float] = []

    with pytest.raises(ScanTimeout):
        sentinel.scans.wait("s1", timeout=0, poll_interval=1, sleep=naps.append)


@pytest.mark.parametrize(
    "url", ["", "ftp://sentinel.example.com", "http://sentinel.example.com", "sentinel.example.com"]
)
def test_unsafe_or_invalid_configuration_is_refused(url: str) -> None:
    with pytest.raises(ConfigurationError):
        SentinelClient(url, token="snt_x")


def test_plain_http_is_fine_without_a_token_or_on_localhost() -> None:
    SentinelClient("http://sentinel.example.com").close()
    SentinelClient("http://127.0.0.1:8000", token="snt_x").close()


def test_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_URL", "https://sentinel.example.com")
    monkeypatch.setenv("SENTINEL_TOKEN", "snt_from_env")

    with SentinelClient.from_env() as sentinel:
        assert sentinel._http.headers["Authorization"] == "Bearer snt_from_env"

    monkeypatch.delenv("SENTINEL_URL")
    with pytest.raises(ConfigurationError):
        SentinelClient.from_env()
