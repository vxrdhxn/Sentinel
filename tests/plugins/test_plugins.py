"""Plugins: discovery, the allowlist, failures, and plugins taking part in scans."""

import subprocess
import sys
from collections.abc import Iterator
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.auth.dependencies import get_current_user
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.main import app
from backend.app.plugins import loader
from backend.app.plugins.loader import PluginKind, PluginState, plugin_registry
from backend.app.scans.configuration import ScanConfiguration, scanner_registry_with_rules
from backend.app.scans.orchestrator import ScanOrchestrationError, ScanOrchestrator
from backend.app.targets.models import RepositoryProvider, RepositoryTarget
from tests.auth_helpers import make_user

EXAMPLE = Path(__file__).resolve().parents[2] / "plugins" / "sentinel-plugin-example"
sys.path.insert(0, str(EXAMPLE))


def ep(name: str, value: str, group: str = loader.SCANNER_GROUP) -> EntryPoint:
    return EntryPoint(name=name, value=value, group=group)


ENTRY_POINTS = {
    loader.SCANNER_GROUP: [
        ep("dotenv", "sentinel_plugin_example.scanner:DotenvScanner"),
        ep("broken", "sentinel_plugin_example.does_not_exist:Scanner"),
        ep("git", "sentinel_plugin_example.scanner:DotenvScanner"),
        ep("Bad Name", "sentinel_plugin_example.scanner:DotenvScanner"),
        ep("not-callable", "sentinel_plugin_example.scanner:SECRET_NAME"),
        ep("bad-results", "tests.plugins.test_plugins:BadResultsScanner"),
    ],
    loader.NOTIFIER_GROUP: [
        ep(
            "log-summary",
            "sentinel_plugin_example.notifier:LogSummaryNotifier",
            loader.NOTIFIER_GROUP,
        ),
    ],
}


class BadResultsScanner:
    def scan(self, scan_input):  # type: ignore[no-untyped-def]
        return [{"secret_type": "not-a-type", "location": "x"}]


@pytest.fixture(autouse=True)
def installed(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(loader, "entry_points", lambda group: ENTRY_POINTS.get(group, []))
    monkeypatch.setattr(
        settings, "plugins", "dotenv,broken,git,Bad Name,not-callable,bad-results,log-summary,ghost"
    )
    plugin_registry.reload()
    yield
    plugin_registry.reload()


def states() -> dict[str, tuple[PluginState, str | None]]:
    return {plugin.name: (plugin.state, plugin.error) for plugin in plugin_registry.plugins()}


def test_allowed_plugins_load_and_problems_are_reported() -> None:
    found = states()

    assert found["dotenv"] == (PluginState.LOADED, None)
    assert found["log-summary"] == (PluginState.LOADED, None)
    assert found["broken"] == (PluginState.FAILED, "import failed (ModuleNotFoundError)")
    assert found["git"] == (PluginState.FAILED, "a plugin cannot replace a built-in scanner")
    assert found["Bad Name"][0] is PluginState.FAILED
    assert found["not-callable"] == (PluginState.FAILED, "the entry point is not callable")


def test_nothing_loads_unless_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "plugins", "")
    plugin_registry.reload()

    assert {state for state, _ in states().values()} == {PluginState.AVAILABLE}
    assert plugin_registry.scanners() == {}
    assert plugin_registry.notifiers() == []


def git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".env").write_text("DB_PASSWORD=s3cr3t-value\nLOG_LEVEL=info\nAPI_KEY=\n")
    (repo / ".env.example").write_text("DB_PASSWORD=real-looking-but-sample\n")
    for args in (
        ["init"],
        ["add", "-A"],
        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init"],
    ):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    return repo


def run(tmp_path: Path, scanners: tuple[str, ...]):  # type: ignore[no-untyped-def]
    repo = git_repo(tmp_path)
    orchestrator = ScanOrchestrator(
        registry=scanner_registry_with_rules(lambda: []), allowed_base_dirs=[tmp_path]
    )
    target = RepositoryTarget(id="repo", provider=RepositoryProvider.GENERIC_GIT, url=str(repo))
    return orchestrator.run_configured(
        target, ScanConfiguration(target_id="repo", scanners=scanners)
    )


def test_a_scanner_plugin_runs_in_a_scan(tmp_path: Path) -> None:
    result = run(tmp_path, ("dotenv",))

    [scored] = result.findings
    assert scored.finding.location == ".env:1"
    assert scored.finding.metadata.scanner_name == "dotenv"
    assert scored.finding.secret_type == "generic_credential"
    assert "s3cr3t" not in scored.model_dump_json()


def test_invalid_plugin_results_fail_the_scan_safely(tmp_path: Path) -> None:
    with pytest.raises(ScanOrchestrationError, match="scanner execution failed"):
        run(tmp_path, ("bad-results",))


def test_notifier_plugins_hear_about_finished_scans() -> None:
    from backend.app.integrations.service import CompositeNotifier
    from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
    from backend.app.scans.store import ScanRecord

    [notifier] = plugin_registry.notifiers()
    job = ScanJob(target_id="repo", status=ScanExecutionStatus.COMPLETED)
    record = ScanRecord(
        job=job,
        execution=ScanExecution(
            scan_id=job.id, status=ScanExecutionStatus.COMPLETED, finding_count=2
        ),
    )

    CompositeNotifier(notifier).scan_finished(record)

    assert notifier.seen == [f"scan {job.id} of repo: completed with 2 finding(s)"]


@pytest.fixture
def api() -> Iterator[TestClient]:
    app.dependency_overrides[get_current_user] = lambda: make_user(Role.ADMIN)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_the_api_lists_plugins_for_admins(api: TestClient) -> None:
    body = api.get("/api/v1/plugins").json()

    by_name = {item["name"]: item for item in body["items"]}
    assert by_name["dotenv"]["state"] == "loaded"
    assert by_name["dotenv"]["kind"] == PluginKind.SCANNER
    assert by_name["broken"]["error"] == "import failed (ModuleNotFoundError)"
    assert body["missing"] == ["ghost"]

    app.dependency_overrides[get_current_user] = lambda: make_user(Role.ANALYST)
    assert api.get("/api/v1/plugins").status_code == 403
