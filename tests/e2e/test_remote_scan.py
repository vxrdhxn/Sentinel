"""Remote repository scanning end to end through the API (#101).

POST /targets (URL) -> POST /scans -> clone into a temporary directory -> GitScanner
(Gitleaks) -> findings -> clone deleted

The "remote" is a bare repository served over HTTP on 127.0.0.1 (tests/git_http.py), so
no network access is needed; settings allow that host for these tests only. In-memory
SQLite. Skipped when gitleaks is not installed.
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, inspect, select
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
from backend.app.models.finding import Finding
from backend.app.models.secret import Secret
from backend.app.scans.configuration import default_scanner_registry
from backend.app.scans.store import InMemoryScanStore
from backend.app.targets.store import InMemoryTargetStore
from tests.auth_helpers import bearer, create_user
from tests.git_http import make_repository, publish, serve

needs_gitleaks = pytest.mark.skipif(shutil.which("gitleaks") is None, reason="needs gitleaks")

# Synthetic values, assembled at runtime so secret scanners don't flag this file.
SECRET_VALUE = "AKIA" + "Z3MSJV4WWNKWW5FD"
TOKEN = "ghp_" + "synthetic0token0for0tests0only0000"


@pytest.fixture
def remote(tmp_path: Path) -> Iterator[str]:
    source = make_repository(
        tmp_path / "source",
        {".env": f"AWS_ACCESS_KEY_ID={SECRET_VALUE}\n", "app.py": "print('billing')\n"},
    )
    root = tmp_path / "served"
    root.mkdir()
    publish(source, root, "billing.git")
    with serve(root) as server:
        yield f"{server.url}/billing.git"


@pytest.fixture
def work_dir(tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    path = tmp_path / "clones"
    monkeypatch.setattr(settings, "scan_work_dir", str(path))
    return path


@pytest.fixture
def local_remotes(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Allow the local test server, and configure a token, for this test only."""
    monkeypatch.setattr(settings, "scan_remote_allowed_schemes", "http")
    monkeypatch.setattr(settings, "scan_remote_allowed_hosts", "127.0.0.1")
    monkeypatch.setattr(settings, "scan_remote_allow_private_hosts", True)
    monkeypatch.setattr(settings, "scan_remote_token", SecretStr(TOKEN))
    monkeypatch.setattr(settings, "scan_remote_token_hosts", "127.0.0.1")


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine, autoflush=False)
    finally:
        engine.dispose()


@pytest.fixture
def client(session_factory) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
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
        yield client
    finally:
        app.dependency_overrides.clear()


def register(client: TestClient, url: str, target_id: str = "billing"):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/targets", json={"id": target_id, "provider": "generic_git", "url": url}
    )


def stored_text(session_factory: sessionmaker[Session]) -> str:
    with session_factory() as db:
        rows = [*db.scalars(select(Finding)), *db.scalars(select(Secret))]
        return " ".join(
            str(getattr(row, column.key)) for row in rows for column in inspect(row).mapper.columns
        )


@needs_gitleaks
@pytest.mark.usefixtures("local_remotes")
def test_remote_repository_is_registered_cloned_scanned_and_cleaned_up(
    client: TestClient, session_factory, remote: str, work_dir: Path, caplog
) -> None:  # type: ignore[no-untyped-def]
    caplog.set_level(logging.DEBUG)
    assert register(client, remote).status_code == 201

    start = client.post("/api/v1/scans", json={"target_id": "billing"})
    assert start.status_code == 202, start.text
    status = client.get(f"/api/v1/scans/{start.json()['scan_id']}")
    findings = client.get("/api/v1/findings", params={"repository": "billing"})

    assert status.json()["status"] == "completed", status.json()
    assert status.json()["finding_count"] >= 1
    [finding] = [i for i in findings.json()["items"] if i["file_path"] == ".env"]
    assert finding["line_number"] == 1

    # The clone is gone, and neither the token nor the secret leaked anywhere.
    assert list(work_dir.iterdir()) == []
    texts = [start.text, status.text, findings.text, stored_text(session_factory), caplog.text]
    for text in texts:
        assert TOKEN not in text
        assert SECRET_VALUE not in text


@needs_gitleaks
@pytest.mark.usefixtures("local_remotes")
def test_failed_clone_fails_the_scan_and_leaves_nothing_behind(
    client: TestClient, remote: str, work_dir: Path
) -> None:
    assert register(client, remote.replace("billing.git", "missing.git")).status_code == 201

    start = client.post("/api/v1/scans", json={"target_id": "billing"})
    status = client.get(f"/api/v1/scans/{start.json()['scan_id']}").json()

    assert status["status"] == "failed"
    assert status["error"] == "repository clone failed"
    assert list(work_dir.iterdir()) == []


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("ssh://git@github.com/org/repo.git", "scheme 'ssh' is not allowed"),
        ("git@github.com:org/repo.git", "scheme 'ssh' is not allowed"),
        ("http://github.com/org/repo.git", "scheme 'http' is not allowed"),
        ("https://10.0.0.5/org/repo.git", "local or private network address"),
        ("https://169.254.169.254/latest/meta-data", "local or private network address"),
        ("https://localhost/org/repo.git", "not a local network name"),
        ("https://git.example.com/org/repo.git", "not in the allowed hosts"),
    ],
)
def test_unsafe_remote_urls_are_rejected_at_registration(
    client: TestClient, url: str, message: str
) -> None:
    response = register(client, url)

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["loc"] == ["body", "url"]
    assert message in error["msg"]
    assert client.get("/api/v1/targets").json()["items"] == []


def test_public_https_repository_on_an_allowed_host_can_be_registered(
    client: TestClient,
) -> None:
    assert register(client, "https://github.com/octocat/Hello-World.git").status_code == 201


def test_local_targets_are_not_subject_to_the_remote_policy(client: TestClient) -> None:
    assert register(client, "/srv/repos/payments").status_code == 201
