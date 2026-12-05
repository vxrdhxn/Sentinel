"""Cloning remote repositories into temporary directories (#101).

Uses a local Git server over HTTP on 127.0.0.1 (tests/git_http.py): real git, no network.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from pydantic import SecretStr

from backend.app.scanners.models import ScanInput, ScanResult
from backend.app.scans.configuration import ScanConfiguration, ScannerRegistry
from backend.app.scans.orchestrator import ScanOrchestrationError, ScanOrchestrator
from backend.app.scans.remote import (
    RemoteCloneError,
    RemoteRepositoryCloner,
    RemoteRepositoryPolicy,
)
from backend.app.targets.models import RepositoryTarget
from tests.git_http import make_repository, publish, serve

TOKEN = "ghp_" + "synthetic0token0for0tests0only0000"


@pytest.fixture
def server(tmp_path: Path):  # type: ignore[no-untyped-def]
    source = make_repository(tmp_path / "source", {"README.md": "# demo\n", "app.py": "x = 1\n"})
    root = tmp_path / "served"
    root.mkdir()
    publish(source, root, "demo.git")
    with serve(root) as state:
        yield state


@pytest.fixture
def work_dir(tmp_path: Path) -> Path:
    return tmp_path / "work"


def local_cloner(work_dir: Path, **kwargs) -> RemoteRepositoryCloner:  # type: ignore[no-untyped-def]
    options = {
        "timeout_seconds": 30,
        "max_size_bytes": 50 * 1024 * 1024,
        "work_dir": work_dir,
        "token": SecretStr(TOKEN),
        "token_hosts": frozenset({"127.0.0.1"}),
    }
    options.update(kwargs)
    policy = RemoteRepositoryPolicy(
        allowed_schemes=frozenset({"http"}),
        allowed_hosts=frozenset({"127.0.0.1"}),
        allow_private_hosts=True,
    )
    return RemoteRepositoryCloner(policy, **options)


def leftovers(work_dir: Path) -> list[Path]:
    return list(work_dir.iterdir()) if work_dir.exists() else []


def test_clone_yields_a_repository_without_a_checkout_and_deletes_it(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    with local_cloner(work_dir).clone(f"{server.url}/demo.git") as path:
        assert (path / ".git").is_dir()
        assert not (path / "app.py").exists()  # --no-checkout: no files written
        clone_path = path

    assert not clone_path.exists()
    assert leftovers(work_dir) == []


def test_clone_is_deleted_when_the_scan_fails(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(RuntimeError, match="scanner exploded"):
        with local_cloner(work_dir).clone(f"{server.url}/demo.git"):
            raise RuntimeError("scanner exploded")

    assert leftovers(work_dir) == []


def test_failed_clone_is_deleted(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(RemoteCloneError, match="repository clone failed"):
        with local_cloner(work_dir).clone(f"{server.url}/missing.git"):
            pass

    assert leftovers(work_dir) == []


def test_size_limit_stops_the_clone(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(RemoteCloneError, match="exceeds the size limit of 1024 bytes"):
        with local_cloner(work_dir, max_size_bytes=1024).clone(f"{server.url}/demo.git"):
            pass

    assert leftovers(work_dir) == []


def test_timeout_stops_the_clone(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    server.delay = 10

    with pytest.raises(TimeoutError, match="clone timed out"):
        with local_cloner(work_dir, timeout_seconds=1).clone(f"{server.url}/demo.git"):
            pass

    assert leftovers(work_dir) == []


def test_redirects_are_not_followed(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    server.redirect_to = "http://169.254.169.254"

    with pytest.raises(RemoteCloneError, match="clone failed"):
        with local_cloner(work_dir).clone(f"{server.url}/demo.git"):
            pass

    assert len(server.requests) == 1  # the redirect target was never contacted
    assert leftovers(work_dir) == []


def test_token_is_never_sent_over_plain_http_nor_logged(server, work_dir, caplog) -> None:  # type: ignore[no-untyped-def]
    caplog.set_level(logging.DEBUG)

    with local_cloner(work_dir).clone(f"{server.url}/demo.git"):
        pass

    assert server.requests
    assert all(request["authorization"] is None for request in server.requests)
    assert TOKEN not in caplog.text


def test_policy_violations_are_refused_before_anything_is_fetched(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    strict = RemoteRepositoryCloner(
        RemoteRepositoryPolicy(
            allowed_schemes=frozenset({"https"}), allowed_hosts=frozenset({"github.com"})
        ),
        timeout_seconds=30,
        max_size_bytes=1024,
        work_dir=work_dir,
    )

    with pytest.raises(ValueError, match="scheme 'http' is not allowed"):
        with strict.clone(f"{server.url}/demo.git"):
            pass

    assert server.requests == []
    assert leftovers(work_dir) == []


# --- Through the orchestrator -------------------------------------------------------------


class RecordingScanner:
    def __init__(self) -> None:
        self.inputs: list[ScanInput] = []
        self.saw_repository: list[bool] = []

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.inputs.append(scan_input)
        self.saw_repository.append(Path(scan_input.extra["repository_path"], ".git").is_dir())
        return []


def remote_target(url: str) -> RepositoryTarget:
    return RepositoryTarget(id="demo", provider="generic_git", url=url)


def test_orchestrator_scans_the_clone_and_deletes_it(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    scanner = RecordingScanner()
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: scanner}),
        allowed_base_dirs=[],
        cloner=local_cloner(work_dir),
    )

    result = orchestrator.run_configured(
        remote_target(f"{server.url}/demo.git"), ScanConfiguration(target_id="demo")
    )

    assert result.target_id == "demo"
    assert scanner.saw_repository == [True]
    assert scanner.inputs[0].extra["repository_url"] == f"{server.url}/demo.git"
    assert leftovers(work_dir) == []


def test_orchestrator_reports_clone_failures_safely(server, work_dir) -> None:  # type: ignore[no-untyped-def]
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": RecordingScanner}),
        allowed_base_dirs=[],
        cloner=local_cloner(work_dir, max_size_bytes=1024),
    )

    with pytest.raises(ScanOrchestrationError, match="exceeds the size limit") as error:
        orchestrator.run_configured(
            remote_target(f"{server.url}/demo.git"), ScanConfiguration(target_id="demo")
        )

    assert str(work_dir) not in str(error.value)
    assert leftovers(work_dir) == []


def test_check_configuration_rejects_disallowed_remote_urls(work_dir) -> None:  # type: ignore[no-untyped-def]
    from backend.app.scans.configuration import ScanConfigurationError

    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": RecordingScanner}),
        allowed_base_dirs=[],
        cloner=RemoteRepositoryCloner(
            RemoteRepositoryPolicy(
                allowed_schemes=frozenset({"https"}), allowed_hosts=frozenset({"github.com"})
            ),
            timeout_seconds=30,
            max_size_bytes=1024,
        ),
    )

    with pytest.raises(ScanConfigurationError, match="not in the allowed hosts"):
        orchestrator.check_configuration(
            remote_target("https://example.com/org/repo.git"), ScanConfiguration(target_id="demo")
        )
