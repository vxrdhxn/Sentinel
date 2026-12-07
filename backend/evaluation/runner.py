"""Run the evaluation: materialize the corpus, scan it through Sentinel, score the result.

Repositories go through the same path a scan request takes after target resolution:
``ScanOrchestrator`` -> ``GitScanner`` (Gitleaks) -> ``FindingNormalizer`` -> risk scoring.
The orchestrator is called directly, so no database or API is involved.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from backend.app.scanners.git import GitScanner
from backend.app.scanners.models import ScanInput
from backend.app.scans.orchestrator import ScanOrchestrator, ScanRequest
from backend.evaluation.dataset import DEFAULT_DATASET_DIR, EvaluationSet
from backend.evaluation.metrics import Detection, evaluate, parse_location

REPORT_VERSION = 1
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
# Environment variables that make Gitleaks load a configuration other than its built-in one.
GITLEAKS_CONFIG_VARIABLES = ("GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML")


class EvaluationError(Exception):
    """The evaluation could not run. The message is safe to print."""


def _tool_version(command: list[str]) -> str | None:
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if process.returncode != 0:
        return None
    return process.stdout.strip() or None


def _sentinel_version() -> str | None:
    try:
        with PYPROJECT.open("rb") as handle:
            return tomllib.load(handle)["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None


def collect_detections(
    evaluation_set: EvaluationSet,
    scanner: GitScanner,
    *,
    scan_history: bool,
    workdir: Path,
) -> tuple[list[Detection], set[str]]:
    """Scan every repository. Returns the detections and the scanner versions reported."""
    orchestrator = ScanOrchestrator(scanner=scanner, allowed_base_dirs=[], max_findings=100_000)
    detections: list[Detection] = []
    versions: set[str] = set()
    for repository in evaluation_set.repositories:
        path = evaluation_set.materialize(repository, workdir)
        request = ScanRequest(
            scan_input=ScanInput(
                target_id=repository.name,
                content="",
                source_path=str(path),
                extra={"repository_path": str(path), "scan_history": scan_history},
            )
        )
        result = orchestrator.run(request)
        for scored in result.findings:
            file, line = parse_location(scored.finding.location)
            versions.add(scored.finding.metadata.scanner_version)
            detections.append(
                Detection(
                    repository=scored.finding.source,
                    file=file,
                    line=line,
                    secret_type=scored.finding.secret_type.value,
                    rule=scored.finding.metadata.detection_method,
                    confidence=scored.finding.confidence,
                )
            )
    return detections, versions


def run_evaluation(
    dataset_dir: Path = DEFAULT_DATASET_DIR,
    *,
    gitleaks_path: str | None = None,
    scan_history: bool = False,
    timeout_seconds: float = 300.0,
) -> dict:
    """Run the full evaluation and return the report as a JSON-serializable dict.

    Raises ``DatasetError`` for a malformed evaluation set and ``EvaluationError`` when
    the scan itself cannot run.
    """
    evaluation_set = EvaluationSet(dataset_dir)
    problems = evaluation_set.validate()
    if problems:
        raise EvaluationError("evaluation set is inconsistent:\n- " + "\n- ".join(problems))

    gitleaks = gitleaks_path or shutil.which("gitleaks")
    if gitleaks is None:
        raise EvaluationError("gitleaks executable not found; install it or pass --gitleaks")

    scanner = GitScanner(gitleaks_path=gitleaks, timeout_seconds=timeout_seconds)
    with tempfile.TemporaryDirectory(prefix="sentinel-eval-") as workdir:
        try:
            detections, versions = collect_detections(
                evaluation_set, scanner, scan_history=scan_history, workdir=Path(workdir)
            )
        except Exception as exc:  # ScanOrchestrationError messages are generic and safe
            raise EvaluationError(f"scan failed: {exc}") from None

    gitleaks_config = {
        name: os.environ[name] for name in GITLEAKS_CONFIG_VARIABLES if name in os.environ
    }
    secrets = sum(entry.label == "secret" for entry in evaluation_set.entries)
    return {
        "report_version": REPORT_VERSION,
        "configuration": {
            "sentinel_version": _sentinel_version(),
            "pipeline": "ScanOrchestrator -> GitScanner -> FindingNormalizer",
            "gitleaks_version": _tool_version([gitleaks, "version"]),
            # The version GitScanner stamps on findings; it should equal gitleaks_version.
            "scanner_versions_reported": sorted(versions),
            "gitleaks_rules": (
                "custom: " + ", ".join(sorted(gitleaks_config))
                if gitleaks_config
                else "built-in default rules"
            ),
            "scan_history": scan_history,
            "matching": "repository + file + line",
            "git_version": _tool_version(["git", "--version"]),
            "python_version": platform.python_version(),
        },
        "dataset": {
            "digest": evaluation_set.digest(),
            "repositories": len(evaluation_set.repositories),
            "entries": len(evaluation_set.entries),
            "secrets": secrets,
            "decoys": len(evaluation_set.entries) - secrets,
        },
        **evaluate(evaluation_set.entries, detections),
    }
