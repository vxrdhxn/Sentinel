import logging

import pytest

from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.risk.models import ExposureLevel, RiskSeverity, RiskSource
from backend.app.risk.scorer import RiskScorer
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scans.orchestrator import (
    ScanOrchestrationError,
    ScanOrchestrationResult,
    ScanOrchestrator,
    ScanRequest,
)

SECRET_VALUE = "AKIAIOSFODNN7EXAMPLE-super-secret"


def make_result(
    secret_type: RawSecretType = RawSecretType.AWS_KEY,
    location: str = "config.py:10",
    confidence: float = 1.0,
) -> ScanResult:
    return ScanResult(
        secret_type=secret_type,
        source="org/repo",
        location=location,
        confidence=confidence,
        metadata=ScannerMetadata(scanner_name="fake", detection_method="rule-x"),
    )


class FakeScanner:
    def __init__(self, results: list[ScanResult]) -> None:
        self.results = results
        self.calls: list[ScanInput] = []

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.calls.append(scan_input)
        return list(self.results)


class FailingScanner:
    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        raise RuntimeError(f"gitleaks crashed while reading {SECRET_VALUE}")


def make_request(**overrides: object) -> ScanRequest:
    values: dict[str, object] = {
        "scan_input": ScanInput(target_id="org/repo", content=SECRET_VALUE),
    }
    values.update(overrides)
    return ScanRequest(**values)


def test_scan_with_no_findings() -> None:
    result = ScanOrchestrator(FakeScanner([])).run(make_request())

    assert isinstance(result, ScanOrchestrationResult)
    assert result.target_id == "org/repo"
    assert result.findings == []
    assert result.finding_count == 0


def test_scan_with_findings() -> None:
    result = ScanOrchestrator(FakeScanner([make_result()])).run(make_request())

    assert result.finding_count == 1
    scored = result.findings[0]
    assert scored.finding.secret_type == SecretType.CLOUD_CREDENTIAL
    assert scored.risk.score > 0


def test_scanner_receives_scan_input() -> None:
    scanner = FakeScanner([])
    request = make_request()

    ScanOrchestrator(scanner).run(request)

    assert scanner.calls == [request.scan_input]


def test_multiple_scanner_results_preserve_order() -> None:
    results = [
        make_result(RawSecretType.AWS_KEY, "a.py:1"),
        make_result(RawSecretType.GITHUB_TOKEN, "b.py:2"),
        make_result(RawSecretType.UNKNOWN, "c.py:3"),
    ]

    result = ScanOrchestrator(FakeScanner(results)).run(make_request())

    assert [f.finding.location for f in result.findings] == ["a.py:1", "b.py:2", "c.py:3"]
    assert [f.finding.secret_type for f in result.findings] == [
        SecretType.CLOUD_CREDENTIAL,
        SecretType.ACCESS_TOKEN,
        SecretType.UNKNOWN,
    ]


def test_normalization_integration() -> None:
    result = ScanOrchestrator(FakeScanner([make_result(RawSecretType.SLACK_TOKEN)])).run(
        make_request()
    )

    assert result.findings[0].finding.secret_type == SecretType.AUTH_TOKEN


def test_risk_scoring_integration_matches_scorer() -> None:
    request = make_request(
        exposure=ExposureLevel.PUBLIC,
        source=RiskSource.GIT,
        high_impact_resource=True,
    )

    result = ScanOrchestrator(FakeScanner([make_result()])).run(request)

    # cloud_credential 30 + confidence 20 + public 25 + git 0 + high impact 15
    risk = result.findings[0].risk
    assert risk.score == 90.0
    assert risk.severity == RiskSeverity.CRITICAL


def test_risk_context_defaults() -> None:
    result = ScanOrchestrator(FakeScanner([make_result()])).run(make_request())

    # cloud_credential 30 + confidence 20 + internal 12 + git 0
    assert result.findings[0].risk.score == 62.0
    assert result.findings[0].risk.severity == RiskSeverity.HIGH


def test_injected_collaborators_are_used() -> None:
    class RecordingScorer(RiskScorer):
        def __init__(self) -> None:
            self.inputs = []

        def score(self, finding):
            self.inputs.append(finding)
            return super().score(finding)

    scorer = RecordingScorer()
    ScanOrchestrator(FakeScanner([make_result()]), scorer=scorer).run(make_request())

    assert len(scorer.inputs) == 1
    assert scorer.inputs[0].confidence == 1.0


def test_scanner_failure_raises_controlled_error() -> None:
    with pytest.raises(ScanOrchestrationError) as exc_info:
        ScanOrchestrator(FailingScanner()).run(make_request())

    assert str(exc_info.value) == "scanner execution failed"
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__suppress_context__ is True


def test_normalization_failure_raises_controlled_error() -> None:
    class BrokenNormalizer:
        def normalize(self, result: ScanResult) -> NormalizedFinding:
            raise KeyError(SECRET_VALUE)

    orchestrator = ScanOrchestrator(FakeScanner([make_result()]), normalizer=BrokenNormalizer())

    with pytest.raises(ScanOrchestrationError, match="finding normalization failed"):
        orchestrator.run(make_request())


def test_scoring_failure_raises_controlled_error() -> None:
    class BrokenScorer:
        def score(self, finding):
            raise ValueError(SECRET_VALUE)

    orchestrator = ScanOrchestrator(FakeScanner([make_result()]), scorer=BrokenScorer())

    with pytest.raises(ScanOrchestrationError, match="risk scoring failed"):
        orchestrator.run(make_request())


def test_deterministic_results() -> None:
    results = [make_result(RawSecretType.AWS_KEY), make_result(RawSecretType.PRIVATE_KEY)]

    first = ScanOrchestrator(FakeScanner(results)).run(make_request())
    second = ScanOrchestrator(FakeScanner(results)).run(make_request())

    assert first.model_dump() == second.model_dump()


def test_empty_scanner_results_do_not_call_scorer() -> None:
    class ExplodingScorer:
        def score(self, finding):
            raise AssertionError("scorer must not be called")

    result = ScanOrchestrator(FakeScanner([]), scorer=ExplodingScorer()).run(make_request())

    assert result.findings == []


def test_preserves_normalized_finding_information() -> None:
    scan_result = make_result(RawSecretType.PRIVATE_KEY, "keys/id_rsa:1", confidence=0.75)

    finding = ScanOrchestrator(FakeScanner([scan_result])).run(make_request()).findings[0].finding

    assert finding.source == scan_result.source
    assert finding.location == "keys/id_rsa:1"
    assert finding.confidence == 0.75
    assert finding.metadata == scan_result.metadata


def test_results_contain_no_plaintext_secret_material() -> None:
    result = ScanOrchestrator(FakeScanner([make_result()])).run(make_request())

    assert SECRET_VALUE not in result.model_dump_json()


def test_errors_and_logs_contain_no_secret_material(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ScanOrchestrationError) as exc_info:
        ScanOrchestrator(FailingScanner()).run(make_request())

    assert SECRET_VALUE not in str(exc_info.value)
    assert SECRET_VALUE not in caplog.text
    assert "RuntimeError" in caplog.text


# --- owners from CODEOWNERS (#131) -----------------------------------------------------


def _git(repository, *args: str) -> None:  # type: ignore[no-untyped-def]
    import subprocess

    subprocess.run(["git", "-C", str(repository), *args], check=True, capture_output=True)


@pytest.fixture
def repository_with_codeowners(tmp_path):  # type: ignore[no-untyped-def]
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "CODEOWNERS").write_text("* @acme/everyone\n/config/ @acme/platform\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "codeowners")
    return tmp_path


def scan_repository(repository, results: list[ScanResult]) -> ScanOrchestrationResult:  # type: ignore[no-untyped-def]
    request = make_request(
        scan_input=ScanInput(
            target_id="org/repo", content="", extra={"repository_path": str(repository)}
        )
    )
    return ScanOrchestrator(scanner=FakeScanner(results)).run(request)


def test_findings_get_owners_from_codeowners(repository_with_codeowners) -> None:  # type: ignore[no-untyped-def]
    result = scan_repository(
        repository_with_codeowners,
        [make_result(location="config/settings.py:4"), make_result(location="README.md:1")],
    )

    owners = [item.finding.suggested_owner for item in result.findings]
    assert owners == ["@acme/platform", "@acme/everyone"]


def test_no_codeowners_means_no_suggestion(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _git(tmp_path, "init", "-q")

    result = scan_repository(tmp_path, [make_result(location="config/settings.py:4")])

    assert result.findings[0].finding.suggested_owner is None


def test_codeowners_failure_never_fails_the_scan(repository_with_codeowners, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def broken(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("boom")

    monkeypatch.setattr("backend.app.scans.orchestrator.read_codeowners", broken)

    result = scan_repository(repository_with_codeowners, [make_result(location="config/x.py:1")])

    assert result.finding_count == 1
    assert result.findings[0].finding.suggested_owner is None


@pytest.mark.parametrize(
    ("location", "high_impact"),
    [
        (".github/workflows/deploy.yml:3", True),
        ("infra/main.tf:8", True),
        ("k8s/secret.yaml:5", True),
        ("src/app.py:10", False),
        ("tests/test_app.py:10", False),
    ],
)
def test_findings_in_pipeline_and_infrastructure_files_score_as_high_impact(
    location: str, high_impact: bool
) -> None:
    orchestrator = ScanOrchestrator(scanner=FakeScanner([make_result(location=location)]))

    [scored] = orchestrator.run(make_request()).findings

    assert scored.risk.breakdown.resource_impact == (15.0 if high_impact else 0.0)
    assert scored.finding.file_context is not None
