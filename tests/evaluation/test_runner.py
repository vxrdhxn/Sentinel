"""End-to-end runs of the evaluation harness with the real Gitleaks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.evaluation.dataset import EvaluationSet
from backend.evaluation.report import to_json, to_markdown
from backend.evaluation.runner import EvaluationError, run_evaluation
from backend.scripts import evaluate_detection

needs_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)


@pytest.fixture(scope="module")
def report() -> dict:
    if shutil.which("gitleaks") is None:
        pytest.skip("gitleaks is not installed")
    return run_evaluation()


@needs_gitleaks
def test_same_inputs_give_the_same_report(report: dict) -> None:
    assert to_json(run_evaluation()) == to_json(report)


@needs_gitleaks
def test_report_records_versions_and_configuration(report: dict) -> None:
    configuration = report["configuration"]
    assert configuration["gitleaks_version"]
    assert configuration["scanner_versions_reported"] == [configuration["gitleaks_version"]]
    assert configuration["scan_history"] is False
    assert configuration["sentinel_version"]
    assert report["dataset"]["digest"] == EvaluationSet().digest()


@needs_gitleaks
def test_report_has_overall_and_per_type_metrics(report: dict) -> None:
    for summary in [report["overall"], *report["by_secret_type"].values()]:
        assert {"precision", "recall", "f1", "false_positive_rate"} <= summary.keys()
    assert {"access_token", "cloud_credential", "private_key"} <= report["by_secret_type"].keys()
    # A floor, not the expected value: catches a pipeline that silently finds nothing.
    assert report["overall"]["recall"] >= 0.5


@needs_gitleaks
def test_reports_never_contain_secret_values(report: dict) -> None:
    rendered = to_json(report) + to_markdown(report)
    for value in EvaluationSet().generated_values():
        assert value not in rendered


@needs_gitleaks
def test_cli_writes_json_report(tmp_path: Path, report: dict) -> None:
    output = tmp_path / "out" / "report.json"

    code = evaluate_detection.main(["--format", "json", "--output", str(output)])

    assert code == 0
    assert json.loads(output.read_text()) == json.loads(to_json(report))


def test_missing_gitleaks_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="scan failed"):
        run_evaluation(gitleaks_path=str(tmp_path / "no-gitleaks"))


def test_cli_reports_an_invalid_dataset(tmp_path: Path, capsys) -> None:
    code = evaluate_detection.main(["--dataset", str(tmp_path)])

    assert code == 1
    assert "cannot read" in capsys.readouterr().err
