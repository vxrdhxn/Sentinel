import logging
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.risk.models import ExposureLevel, RiskSource
from backend.app.risk.scorer import RiskScorer
from backend.app.scanners.base import Scanner
from backend.app.scanners.git.scanner import GitScanner
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.configuration import (
    DEFAULT_SCANNERS,
    GIT_SCANNER,
    ScanConfiguration,
    ScanConfigurationError,
    ScannerRegistry,
    ScanOptions,
    TargetMismatchError,
    UnknownScannerError,
    build_scan_input,
    default_scanner_registry,
)
from backend.app.scans.orchestrator import ScanOrchestrationError, ScanOrchestrator, ScanRequest
from backend.app.targets.models import RepositoryProvider, RepositoryTarget

LOCAL_PATH = "C:\\repos\\sentinel" if sys.platform == "win32" else "/repos/sentinel"


def make_target(**overrides: object) -> RepositoryTarget:
    values: dict[str, object] = {
        "id": "sentinel",
        "provider": RepositoryProvider.GENERIC_GIT,
        "url": LOCAL_PATH,
    }
    values.update(overrides)
    return RepositoryTarget(**values)


def make_result(scanner_name: str, location: str = "config.py:1") -> ScanResult:
    return ScanResult(
        secret_type=RawSecretType.AWS_KEY,
        source="sentinel",
        location=location,
        confidence=0.9,
        metadata=ScannerMetadata(scanner_name=scanner_name, detection_method="rule"),
    )


class RecordingScanner:
    def __init__(self, name: str, log: list[str], results: int = 1) -> None:
        self.name = name
        self.log = log
        self.results = results
        self.inputs: list[ScanInput] = []

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.log.append(self.name)
        self.inputs.append(scan_input)
        return [make_result(self.name, f"{self.name}.py:{i}") for i in range(self.results)]


class FailingScanner:
    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        raise RuntimeError("leaked hunter2 while scanning")


# --- ScanConfiguration -----------------------------------------------------------------


def test_configuration_defaults() -> None:
    config = ScanConfiguration(target_id="sentinel")

    assert config.scanners == DEFAULT_SCANNERS == (GIT_SCANNER,)
    assert config.options == ScanOptions(scan_history=False)


def test_scanner_names_are_normalized_and_deduplicated_in_order() -> None:
    config = ScanConfiguration(target_id="sentinel", scanners=[" Beta", "alpha", "BETA", "git"])

    assert config.scanners == ("beta", "alpha", "git")


@pytest.mark.parametrize(
    "scanners",
    [[], ["has space"], ["1starts-with-digit"], ["bad!"], ["x" * 65], [""], [3], "git"],
)
def test_invalid_scanner_lists_are_rejected(scanners: object) -> None:
    with pytest.raises(ValidationError):
        ScanConfiguration(target_id="sentinel", scanners=scanners)


@pytest.mark.parametrize("target_id", ["", "-leading", "has space", "a/b", "x" * 129])
def test_invalid_target_ids_are_rejected(target_id: str) -> None:
    with pytest.raises(ValidationError):
        ScanConfiguration(target_id=target_id)


def test_unknown_fields_and_options_are_rejected() -> None:
    with pytest.raises(ValidationError):
        ScanConfiguration(target_id="sentinel", depth=3)
    with pytest.raises(ValidationError):
        ScanConfiguration(target_id="sentinel", options={"follow_symlinks": True})


def test_configuration_is_immutable() -> None:
    config = ScanConfiguration(target_id="sentinel")

    with pytest.raises(ValidationError):
        config.scanners = ("other",)  # type: ignore[misc]


def test_configuration_round_trips_through_json() -> None:
    config = ScanConfiguration(
        target_id="sentinel",
        scanners=["git", "extra"],
        options={"scan_history": True},
    )

    assert ScanConfiguration.model_validate_json(config.model_dump_json()) == config


# --- ScannerRegistry -------------------------------------------------------------------


def test_default_registry_provides_the_built_in_scanners() -> None:
    registry = default_scanner_registry()

    assert registry.names == ("aws", GIT_SCANNER, "kubernetes")
    (selected,) = registry.select(ScanConfiguration(target_id="sentinel"))
    assert selected.name == GIT_SCANNER
    assert isinstance(selected.scanner, GitScanner)
    assert isinstance(selected.scanner, Scanner)


def test_registry_selects_scanners_in_configuration_order() -> None:
    log: list[str] = []
    registry = ScannerRegistry(
        {
            "alpha": lambda: RecordingScanner("alpha", log),
            "beta": lambda: RecordingScanner("beta", log),
            "gamma": lambda: RecordingScanner("gamma", log),
        }
    )

    selected = registry.select(ScanConfiguration(target_id="sentinel", scanners=["gamma", "alpha"]))

    assert [item.name for item in selected] == ["gamma", "alpha"]
    assert registry.names == ("alpha", "beta", "gamma")


def test_registry_builds_fresh_scanner_instances() -> None:
    registry = ScannerRegistry({"git": GitScanner})
    config = ScanConfiguration(target_id="sentinel")

    (first,) = registry.select(config)
    (second,) = registry.select(config)

    assert first.scanner is not second.scanner


def test_unknown_scanner_fails_before_any_scanner_is_built() -> None:
    built: list[str] = []

    def factory() -> RecordingScanner:
        built.append("git")
        return RecordingScanner("git", [])

    registry = ScannerRegistry({"git": factory})

    with pytest.raises(UnknownScannerError) as exc_info:
        registry.select(ScanConfiguration(target_id="sentinel", scanners=["git", "nope", "nah"]))

    assert exc_info.value.names == ("nope", "nah")
    assert isinstance(exc_info.value, ScanConfigurationError)
    assert built == []


def test_registry_rejects_invalid_names() -> None:
    with pytest.raises(ValueError):
        ScannerRegistry({"Bad Name": GitScanner})


def test_registry_is_isolated_from_source_mapping() -> None:
    factories = {"git": GitScanner}
    registry = ScannerRegistry(factories)
    factories["extra"] = GitScanner

    assert registry.is_registered("extra") is False


# --- build_scan_input ------------------------------------------------------------------


def test_build_scan_input_for_local_target() -> None:
    target = make_target(default_branch="main")
    config = ScanConfiguration(target_id="sentinel", options={"scan_history": True})

    scan_input = build_scan_input(target, config)

    assert scan_input.target_id == "sentinel"
    assert scan_input.content == ""
    assert scan_input.extra == {
        "repository_url": LOCAL_PATH,
        "repository_path": LOCAL_PATH,
        "scan_history": True,
        "default_branch": "main",
    }


def test_build_scan_input_converts_file_url_to_path() -> None:
    url = "file:///C:/repos/sentinel" if sys.platform == "win32" else "file:///repos/sentinel"

    scan_input = build_scan_input(make_target(url=url), ScanConfiguration(target_id="sentinel"))

    assert scan_input.extra["repository_path"] == LOCAL_PATH


def test_build_scan_input_for_remote_target_has_no_local_path() -> None:
    target = make_target(provider=RepositoryProvider.GITHUB, url="https://github.com/org/repo")

    scan_input = build_scan_input(target, ScanConfiguration(target_id="sentinel"))

    assert "repository_path" not in scan_input.extra
    assert "default_branch" not in scan_input.extra
    assert scan_input.extra["repository_url"] == "https://github.com/org/repo"
    assert scan_input.extra["scan_history"] is False


def test_build_scan_input_rejects_mismatched_target() -> None:
    with pytest.raises(TargetMismatchError):
        build_scan_input(make_target(), ScanConfiguration(target_id="other"))


# --- ScanOrchestrator.run_configured ---------------------------------------------------


def make_orchestrator(**scanners: RecordingScanner) -> ScanOrchestrator:
    registry = ScannerRegistry({name: (lambda s=s: s) for name, s in scanners.items()})
    return ScanOrchestrator(
        registry=registry,
        allowed_base_dirs=[Path(LOCAL_PATH).parent],
    )


def test_run_configured_executes_selected_scanners_in_order() -> None:
    log: list[str] = []
    alpha = RecordingScanner("alpha", log, results=2)
    beta = RecordingScanner("beta", log, results=1)
    unused = RecordingScanner("unused", log)
    orchestrator = make_orchestrator(alpha=alpha, beta=beta, unused=unused)

    result = orchestrator.run_configured(
        make_target(),
        ScanConfiguration(target_id="sentinel", scanners=["beta", "alpha"]),
    )

    assert log == ["beta", "alpha"]
    assert unused.inputs == []
    assert result.target_id == "sentinel"
    assert [f.finding.metadata.scanner_name for f in result.findings] == [
        "beta",
        "alpha",
        "alpha",
    ]
    assert alpha.inputs == beta.inputs
    assert alpha.inputs[0].extra["repository_path"] == LOCAL_PATH


def test_run_configured_passes_options_and_risk_context() -> None:
    log: list[str] = []
    git = RecordingScanner("git", log)
    orchestrator = make_orchestrator(git=git)

    public = orchestrator.run_configured(
        make_target(),
        ScanConfiguration(target_id="sentinel", options={"scan_history": True}),
        exposure=ExposureLevel.PUBLIC,
        high_impact_resource=True,
    )
    internal = orchestrator.run_configured(make_target(), ScanConfiguration(target_id="sentinel"))

    assert git.inputs[0].extra["scan_history"] is True
    assert git.inputs[1].extra["scan_history"] is False
    assert public.findings[0].risk.score > internal.findings[0].risk.score


def test_run_configured_unknown_scanner_raises_generic_error() -> None:
    orchestrator = make_orchestrator(git=RecordingScanner("git", []))

    with pytest.raises(ScanOrchestrationError, match="invalid scan configuration"):
        orchestrator.run_configured(
            make_target(),
            ScanConfiguration(target_id="sentinel", scanners=["missing"]),
        )


def test_run_configured_target_mismatch_raises_generic_error() -> None:
    orchestrator = make_orchestrator(git=RecordingScanner("git", []))

    with pytest.raises(ScanOrchestrationError, match="invalid scan configuration"):
        orchestrator.run_configured(make_target(), ScanConfiguration(target_id="other"))


def test_run_configured_scanner_failure_is_sanitized(caplog: pytest.LogCaptureFixture) -> None:
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": FailingScanner}),
        allowed_base_dirs=[Path(LOCAL_PATH).parent],
    )

    with caplog.at_level(logging.DEBUG), pytest.raises(ScanOrchestrationError) as exc_info:
        orchestrator.run_configured(make_target(), ScanConfiguration(target_id="sentinel"))

    assert str(exc_info.value) == "scanner execution failed"
    assert exc_info.value.__cause__ is None
    assert "hunter2" not in caplog.text


def test_run_configured_findings_use_git_risk_source() -> None:
    captured: list[RiskSource] = []

    class CapturingScorer:
        def score(self, finding):  # type: ignore[no-untyped-def]
            captured.append(finding.source)
            return RiskScorer().score(finding)

    orchestrator = ScanOrchestrator(
        scorer=CapturingScorer(),
        registry=ScannerRegistry({"git": lambda: RecordingScanner("git", [])}),
        allowed_base_dirs=[Path(LOCAL_PATH).parent],
    )

    orchestrator.run_configured(make_target(), ScanConfiguration(target_id="sentinel"))

    assert captured == [RiskSource.GIT]


def test_run_without_scanner_raises_generic_error() -> None:
    with pytest.raises(ScanOrchestrationError, match="no scanner configured"):
        ScanOrchestrator().run(ScanRequest(scan_input=ScanInput(target_id="t", content="")))


def test_local_target_outside_allowed_directory_is_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()

    target = make_target(url=str(outside))
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: RecordingScanner("git", [])}),
        allowed_base_dirs=[allowed],
    )

    with pytest.raises(ScanConfigurationError, match="outside allowed"):
        orchestrator.check_configuration(target, ScanConfiguration(target_id="sentinel"))


def test_local_target_path_traversal_is_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()

    traversal = allowed / ".." / "outside"
    target = make_target(url=str(traversal))
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: RecordingScanner("git", [])}),
        allowed_base_dirs=[allowed],
    )

    with pytest.raises(ScanConfigurationError, match="outside allowed"):
        orchestrator.check_configuration(target, ScanConfiguration(target_id="sentinel"))


def test_local_target_symlink_escape_is_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    link = allowed / "linked-repo"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable on this platform")

    target = make_target(url=str(link))
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: RecordingScanner("git", [])}),
        allowed_base_dirs=[allowed],
    )

    with pytest.raises(ScanConfigurationError, match="outside allowed"):
        orchestrator.check_configuration(target, ScanConfiguration(target_id="sentinel"))


def test_local_target_without_allow_list_is_rejected() -> None:
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: RecordingScanner("git", [])}),
        allowed_base_dirs=[],
    )

    with pytest.raises(ScanConfigurationError, match="not configured"):
        orchestrator.check_configuration(make_target(), ScanConfiguration(target_id="sentinel"))


def test_findings_are_capped_per_scan() -> None:
    scanner = RecordingScanner("git", [], results=5)
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: scanner}),
        allowed_base_dirs=[Path(LOCAL_PATH).parent],
        max_findings=2,
    )

    result = orchestrator.run_configured(
        make_target(),
        ScanConfiguration(target_id="sentinel"),
    )

    assert result.finding_count == 2
    assert result.truncated is True


def test_results_that_fit_the_cap_are_not_truncated() -> None:
    scanner = RecordingScanner("git", [], results=2)
    orchestrator = ScanOrchestrator(
        registry=ScannerRegistry({"git": lambda: scanner}),
        allowed_base_dirs=[Path(LOCAL_PATH).parent],
        max_findings=2,
    )

    result = orchestrator.run_configured(
        make_target(),
        ScanConfiguration(target_id="sentinel"),
    )

    assert result.finding_count == 2
    assert result.truncated is False


def test_a_branch_can_be_chosen_for_remote_targets_only() -> None:
    from backend.app.scans.configuration import (
        ScanConfiguration,
        ScanConfigurationError,
        ScanOptions,
        build_scan_input,
    )
    from backend.app.targets.models import RepositoryProvider, RepositoryTarget

    configuration = ScanConfiguration(target_id="repo", options=ScanOptions(branch="feature/x"))
    remote = RepositoryTarget(
        id="repo", provider=RepositoryProvider.GITHUB, url="https://github.com/acme/app.git"
    )
    local = RepositoryTarget(id="repo", provider=RepositoryProvider.GENERIC_GIT, url="/srv/app")

    assert build_scan_input(remote, configuration).extra["branch"] == "feature/x"
    with pytest.raises(ScanConfigurationError, match="remote targets"):
        build_scan_input(local, configuration)


@pytest.mark.parametrize("branch", ["", "-rf", "a..b", "x:y", "refs/heads/../main", "a b"])
def test_unsafe_branch_names_are_refused(branch: str) -> None:
    from pydantic import ValidationError

    from backend.app.scans.configuration import ScanOptions

    with pytest.raises(ValidationError):
        ScanOptions(branch=branch)
