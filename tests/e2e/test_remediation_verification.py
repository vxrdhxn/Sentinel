"""End-to-end remediation verification (#98) through the API with the real GitScanner.

POST /targets -> POST /scans -> PATCH /findings/{id}/status (remediated) -> fix the
repository -> POST /scans -> GET /findings/{id} and its history

In-memory SQLite shared by the scan recorder and the findings API. Skipped when gitleaks
is not installed.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.scans import get_finding_recorder, get_scan_store, get_scanner_registry
from backend.app.api.v1.targets import get_target_store
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.scans.configuration import default_scanner_registry
from backend.app.scans.store import InMemoryScanStore
from backend.app.targets.store import InMemoryTargetStore
from tests.auth_helpers import bearer, create_user

pytestmark = pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not installed")

# Assembled at runtime so secret scanners don't flag this source file.
SECRET_VALUE = "AKIA" + "Z3MSJV4WWNKWW5FD"
TARGET_ID = "billing-service"


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Sentinel Test", "-c", "user.email=test@sentinel.local", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    repo = tmp_path / TARGET_ID
    repo.mkdir()
    git(repo, "init")
    (repo / ".env").write_text(f"AWS_ACCESS_KEY_ID={SECRET_VALUE}\n")
    (repo / "app.py").write_text("print('billing')\n")
    commit(repo, "initial")
    return repo


@pytest.fixture
def client(monkeypatch, repository: Path) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "scan_allowed_base_dirs", tempfile.gettempdir())
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False)
    scans, targets = InMemoryScanStore(), InMemoryTargetStore()

    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_scan_store] = lambda: scans
    app.dependency_overrides[get_target_store] = lambda: targets
    app.dependency_overrides[get_scanner_registry] = default_scanner_registry
    app.dependency_overrides[get_finding_recorder] = lambda: SessionFindingRecorder(session_factory)
    with session_factory() as db:
        admin = create_user(db, Role.ADMIN)
    try:
        client = TestClient(app)
        client.headers.update(bearer(client, admin.email))
        response = client.post(
            "/api/v1/targets",
            json={"id": TARGET_ID, "provider": "generic_git", "url": str(repository)},
        )
        assert response.status_code == 201, response.text
        yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def scan(client: TestClient) -> str:
    start = client.post("/api/v1/scans", json={"target_id": TARGET_ID})
    assert start.status_code == 202, start.text
    # TestClient runs background tasks before returning, so the scan has finished here.
    scan_id = start.json()["scan_id"]
    assert client.get(f"/api/v1/scans/{scan_id}").json()["status"] == "completed"
    return scan_id


def only_finding(client: TestClient) -> dict:
    [finding] = client.get("/api/v1/findings", params={"repository": TARGET_ID}).json()["items"]
    return finding


def remediate(client: TestClient, finding_id: str) -> None:
    response = client.patch(
        f"/api/v1/findings/{finding_id}/status",
        json={"status": "remediated", "comment": "Key rotated and removed"},
    )
    assert response.status_code == 200, response.text


def history(client: TestClient, finding_id: str) -> list[dict]:
    return client.get(f"/api/v1/findings/{finding_id}/events").json()["items"]


def test_remediation_is_verified_by_rescan_and_regression_reopens(
    client: TestClient, repository: Path
) -> None:
    scan(client)
    finding = only_finding(client)
    assert finding["verification_status"] is None
    remediate(client, finding["id"])

    # Fixed in the code; the secret stays in Git history.
    (repository / ".env").unlink()
    commit(repository, "remove credential")
    verifying_scan = scan(client)

    verified = only_finding(client)
    assert verified["status"] == "remediated"
    assert verified["verification_status"] == "verified"
    assert verified["verification_scan_id"] == verifying_scan
    assert verified["verification_updated_at"] is not None
    [event, *_] = history(client, finding["id"])
    assert event["type"] == "verification_changed"
    assert event["actor"] == f"scan:{verifying_scan}"
    assert event["to_verification"] == "verified"
    assert "still in Git history" in event["comment"]

    # The secret comes back.
    (repository / ".env").write_text(f"AWS_ACCESS_KEY_ID={SECRET_VALUE}\n")
    commit(repository, "restore old config")
    regressing_scan = scan(client)

    regressed = only_finding(client)
    assert regressed["id"] == finding["id"]
    assert regressed["status"] == "confirmed"
    assert regressed["verification_status"] == "regressed"
    assert "remediated" in regressed["allowed_transitions"]
    [event, *_] = history(client, finding["id"])
    assert event["actor"] == f"scan:{regressing_scan}"
    assert (event["from_status"], event["to_status"]) == ("remediated", "confirmed")
    assert (event["from_verification"], event["to_verification"]) == ("verified", "regressed")

    # Every change is in the history, newest first, and none exposes the secret.
    events = history(client, finding["id"])
    assert [e["type"] for e in events] == [
        "verification_changed",
        "verification_changed",
        "status_changed",
    ]
    for response_text in (str(events), str(regressed)):
        assert SECRET_VALUE not in response_text


def test_open_finding_fixed_without_status_change_is_flagged_not_closed(
    client: TestClient, repository: Path
) -> None:
    scan(client)
    finding = only_finding(client)
    assert finding["status"] == "discovered"

    # Fixed and purged from history: a fresh orphan branch without the file replaces the
    # old branch, so no ref reaches the commit that added the secret.
    old_branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    git(repository, "checkout", "--orphan", "clean")
    (repository / ".env").unlink()
    commit(repository, "clean history")
    git(repository, "branch", "-D", old_branch)
    rescan_id = scan(client)

    flagged = only_finding(client)
    assert flagged["id"] == finding["id"]
    assert flagged["status"] == "discovered"
    assert flagged["verification_status"] == "not_detected"
    assert flagged["verification_scan_id"] == rescan_id
