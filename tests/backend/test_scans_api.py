from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from backend.app.api.v1.scans import get_scan_store, get_scanner
from backend.app.main import app
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.store import InMemoryScanStore

SECRET_VALUE = "AKIAIOSFODNN7EXAMPLE-super-secret"
REPOSITORY_PATH = "/srv/repos/private-checkout"


def make_result(location: str) -> ScanResult:
    return ScanResult(
        secret_type=RawSecretType.AWS_KEY,
        source="org/repo",
        location=location,
        confidence=1.0,
        metadata=ScannerMetadata(scanner_name="fake", detection_method="aws-access-key"),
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
        raise RuntimeError(f"gitleaks crashed in {REPOSITORY_PATH} reading {SECRET_VALUE}")


@pytest.fixture
def scanner() -> FakeScanner:
    return FakeScanner([make_result("config.py:10"), make_result(".env:3")])


@pytest.fixture
def client(scanner) -> Iterator[TestClient]:
    store = InMemoryScanStore()
    app.dependency_overrides[get_scan_store] = lambda: store
    app.dependency_overrides[get_scanner] = lambda: scanner
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def start_scan(client: TestClient, **overrides: object):
    body: dict[str, object] = {"target_id": "org/repo", "repository_path": REPOSITORY_PATH}
    body.update(overrides)
    return client.post("/api/v1/scans", json=body)


def test_start_scan_returns_accepted(client: TestClient) -> None:
    response = start_scan(client)

    assert response.status_code == 202
    body = response.json()
    assert set(body) == {"scan_id", "execution_id", "target_id", "status"}
    assert body["target_id"] == "org/repo"
    assert body["status"] == "pending"
    UUID(body["scan_id"])
    UUID(body["execution_id"])


def test_start_scan_sets_location_header(client: TestClient) -> None:
    response = start_scan(client)

    scan_id = response.json()["scan_id"]
    assert response.headers["location"].endswith(f"/api/v1/scans/{scan_id}")


def test_scan_status_after_completion(client: TestClient) -> None:
    scan_id = start_scan(client).json()["scan_id"]

    response = client.get(f"/api/v1/scans/{scan_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["scan_id"] == scan_id
    assert body["status"] == "completed"
    assert body["finding_count"] == 2
    assert body["started_at"] is not None
    assert body["completed_at"] is not None
    assert body["failed_at"] is None
    assert body["error"] is None


def test_start_scan_passes_inputs_to_scanner(client: TestClient, scanner: FakeScanner) -> None:
    start_scan(client, scan_history=True)

    [scan_input] = scanner.calls
    assert scan_input.target_id == "org/repo"
    assert scan_input.extra == {"repository_path": REPOSITORY_PATH, "scan_history": True}


@pytest.mark.parametrize("scanner", [FakeScanner([])])
def test_scan_with_no_findings(client: TestClient) -> None:
    scan_id = start_scan(client).json()["scan_id"]

    body = client.get(f"/api/v1/scans/{scan_id}").json()

    assert body["status"] == "completed"
    assert body["finding_count"] == 0


@pytest.mark.parametrize("scanner", [FailingScanner()])
def test_failed_scan_reports_generic_error(client: TestClient) -> None:
    start = start_scan(client)
    assert start.status_code == 202

    response = client.get(f"/api/v1/scans/{start.json()['scan_id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["failed_at"] is not None
    assert body["completed_at"] is None
    assert body["error"] == "scanner execution failed"
    assert SECRET_VALUE not in response.text
    assert REPOSITORY_PATH not in response.text


def test_responses_never_expose_sensitive_information(client: TestClient) -> None:
    start = start_scan(client)
    status = client.get(f"/api/v1/scans/{start.json()['scan_id']}")

    for response in (start, status):
        text = response.text
        assert REPOSITORY_PATH not in text
        assert "repository_path" not in text
        assert "config.py" not in text
        assert "aws-access-key" not in text


def test_get_unknown_scan_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/scans/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json() == {"detail": "Scan not found"}


def test_get_scan_invalid_id_returns_422(client: TestClient) -> None:
    response = client.get("/api/v1/scans/not-a-uuid")

    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"target_id": "org/repo"},
        {"repository_path": REPOSITORY_PATH},
        {"target_id": "", "repository_path": REPOSITORY_PATH},
        {"target_id": "   ", "repository_path": REPOSITORY_PATH},
        {"target_id": "org/repo", "repository_path": ""},
        {"target_id": "x" * 501, "repository_path": REPOSITORY_PATH},
        {"target_id": "org/repo", "repository_path": "/" + "a" * 1000},
        {"target_id": "org/repo", "repository_path": "/repos/a\x00b"},
        {"target_id": "org\nrepo", "repository_path": REPOSITORY_PATH},
        {"target_id": "org/repo", "repository_path": REPOSITORY_PATH, "source": "nope"},
        {"target_id": "org/repo", "repository_path": REPOSITORY_PATH, "exposure": "nope"},
        {"target_id": "org/repo", "repository_path": REPOSITORY_PATH, "unknown": 1},
        {"target_id": 123, "repository_path": REPOSITORY_PATH},
    ],
)
def test_start_scan_rejects_invalid_input(
    client: TestClient, scanner: FakeScanner, body: dict
) -> None:
    response = client.post("/api/v1/scans", json=body)

    assert response.status_code == 422
    assert scanner.calls == []


def test_start_scan_accepts_risk_context(client: TestClient) -> None:
    response = start_scan(
        client,
        source="cicd",
        exposure="public",
        high_impact_resource=True,
    )

    assert response.status_code == 202


def test_start_scan_strips_whitespace(client: TestClient, scanner: FakeScanner) -> None:
    response = start_scan(client, target_id="  org/repo  ")

    assert response.json()["target_id"] == "org/repo"
    assert scanner.calls[0].target_id == "org/repo"


def test_each_scan_gets_unique_id(client: TestClient) -> None:
    first = start_scan(client).json()["scan_id"]
    second = start_scan(client).json()["scan_id"]

    assert first != second
    assert client.get(f"/api/v1/scans/{first}").status_code == 200
    assert client.get(f"/api/v1/scans/{second}").status_code == 200
