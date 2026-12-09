from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from backend.app.analysis.context import value_fingerprint
from backend.app.config import settings
from backend.app.rules.gitleaks_config import build_gitleaks_config
from backend.app.rules.models import DetectionRule
from backend.app.scanners.base import Scanner
from backend.app.scanners.confidence import score_confidence
from backend.app.scanners.liveness import Candidate, LivenessChecker
from backend.app.scanners.models import (
    Liveness,
    RawSecretType,
    ScanInput,
    ScannerMetadata,
    ScanResult,
)


class GitScanner(Scanner):
    """Secret scanner for local Git repositories."""

    def __init__(
        self,
        gitleaks_path: str | None = None,
        timeout_seconds: float | None = None,
        custom_rules: Sequence[DetectionRule] = (),
        liveness_checker: LivenessChecker | None = None,
    ) -> None:
        self.gitleaks_path = gitleaks_path
        # Asks providers whether detected tokens still work (#156); None turns it off.
        self.liveness_checker = liveness_checker
        # Run alongside Gitleaks' built-in rules (#136).
        self.custom_rules = tuple(custom_rules)
        self.timeout_seconds = (
            settings.scan_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        repository_path = scan_input.extra.get("repository_path")

        if not repository_path:
            raise ValueError("repository_path is required")

        repository = Path(repository_path)

        if not repository.exists():
            raise ValueError("repository path does not exist")

        if not repository.is_dir():
            raise ValueError("repository path must be a directory")

        if not (repository / ".git").exists():
            raise ValueError("repository path is not a Git repository")

        scan_history = scan_input.extra.get("scan_history", False)
        detections = self._run_gitleaks(repository, scan_history)
        head = _HeadTree(repository, self.timeout_seconds)
        liveness = self._check_liveness(detections)

        return [
            self._normalize_detection(
                detection,
                scan_input,
                head.contains(detection),
                status,
            )
            for detection, status in zip(detections, liveness, strict=True)
        ]

    def _check_liveness(self, detections: list[dict]) -> list[Liveness | None]:
        if self.liveness_checker is None:
            return [None] * len(detections)
        return self.liveness_checker.check_all(
            [
                Candidate(
                    rule_id=str(detection.get("RuleID", "unknown")),
                    secret=detection.get("Secret") or None,
                )
                for detection in detections
            ]
        )

    def _run_gitleaks(
        self,
        repository: Path,
        scan_history: bool,
    ) -> list[dict]:
        executable = self.gitleaks_path or shutil.which("gitleaks")

        if executable is None:
            raise RuntimeError("gitleaks executable not found")

        command = [
            executable,
            "git",
            "--report-format",
            "json",
            "--report-path",
            "-",
            str(repository),
        ]

        if scan_history:
            command.append("--log-opts=--all")

        config = build_gitleaks_config(self.custom_rules)
        with tempfile.TemporaryDirectory(prefix="sentinel-rules-") as workdir:
            if config is not None:
                config_path = Path(workdir) / "gitleaks.toml"
                config_path.write_text(config, encoding="utf-8")
                command += ["--config", str(config_path)]
            try:
                process = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=self.timeout_seconds,
                )
            except subprocess.TimeoutExpired:
                raise TimeoutError("scan timed out") from None

        if process.returncode not in (0, 1):
            raise RuntimeError("gitleaks scan failed")

        if not process.stdout.strip():
            return []

        return json.loads(process.stdout)

    def _normalize_detection(
        self,
        detection: dict,
        scan_input: ScanInput,
        present_in_current_tree: bool | None = None,
        liveness: Liveness | None = None,
    ) -> ScanResult:
        rule_id = detection.get("RuleID", "unknown")
        file_path = detection.get("File", "unknown")
        start_line = detection.get("StartLine")

        location = file_path
        if start_line is not None:
            location = f"{file_path}:{start_line}"

        # Gitleaks reports 0 when a rule has no entropy check: measure it ourselves then.
        entropy = detection.get("Entropy") or None
        confidence = score_confidence(
            rule_id,
            detection.get("Secret") or detection.get("Match"),
            file_path,
            float(entropy) if isinstance(entropy, int | float) else None,
        )
        if liveness is Liveness.ACTIVE:
            # The provider accepted it: certainly a real secret, wherever it was found.
            confidence = 1.0
        return ScanResult(
            secret_type=self._map_secret_type(rule_id),
            source=scan_input.target_id,
            location=location,
            confidence=confidence,
            metadata=ScannerMetadata(
                scanner_name="gitleaks",
                scanner_version="8.30.1",
                detection_method=rule_id,
            ),
            present_in_current_tree=present_in_current_tree,
            liveness=liveness,
            commit=_text(detection.get("Commit"), 64),
            commit_author=_text(detection.get("Author"), 200),
            committed_at=_timestamp(detection.get("Date")),
            value_fingerprint=value_fingerprint(detection.get("Secret") or None),
        )

    def _map_secret_type(self, rule_id: str) -> RawSecretType:
        return map_secret_type(rule_id)


def map_secret_type(rule_id: str) -> RawSecretType:
    """The kind of secret a Gitleaks rule detects."""
    rule = rule_id.lower()
    if "aws" in rule:
        return RawSecretType.AWS_KEY
    if "github" in rule:
        return RawSecretType.GITHUB_TOKEN
    if "slack" in rule:
        return RawSecretType.SLACK_TOKEN
    if "private-key" in rule or "private_key" in rule:
        return RawSecretType.PRIVATE_KEY
    if "password" in rule:
        return RawSecretType.GENERIC_PASSWORD
    return RawSecretType.UNKNOWN


_UNKNOWN = object()


class _HeadTree:
    """Tells whether a detected secret is still in its file as of HEAD.

    Gitleaks' git mode reads the whole history, so a secret deleted from the code is
    still reported. Remediation verification (#98) needs to tell the two apart. The
    secret is compared in memory only and never logged or returned.
    """

    def __init__(self, repository: Path, timeout_seconds: float) -> None:
        self._repository = repository
        self._timeout = timeout_seconds
        self._git = shutil.which("git")
        self._has_head: bool | None = None
        # Path -> contents at HEAD; None if HEAD lacks the file; _UNKNOWN if git failed.
        self._files: dict[str, str | None | object] = {}

    def contains(self, detection: dict) -> bool | None:
        file_path = detection.get("File")
        secret = detection.get("Secret") or detection.get("Match")
        if not file_path or not secret or not self._head_exists():
            return None
        if file_path not in self._files:
            self._files[file_path] = self._read_at_head(file_path)
        text = self._files[file_path]
        if text is _UNKNOWN:
            return None
        return isinstance(text, str) and secret in text

    def _head_exists(self) -> bool:
        if self._has_head is None:
            self._has_head = self._git_ok(["rev-parse", "--verify", "--quiet", "HEAD"])
        return self._has_head

    def _read_at_head(self, file_path: str) -> str | None | object:
        """The file at HEAD; None if HEAD does not have it; _UNKNOWN if git failed to run."""
        process = self._run(["show", f"HEAD:{file_path}"])
        if process is None:
            return _UNKNOWN
        if process.returncode != 0:
            # HEAD exists (checked first), so a failed lookup means the path is not in it.
            return None
        return process.stdout.decode("utf-8", errors="replace")

    def _git_ok(self, args: list[str]) -> bool:
        process = self._run(args)
        return process is not None and process.returncode == 0

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[bytes] | None:
        if self._git is None:
            return None
        try:
            return subprocess.run(
                [self._git, "-C", str(self._repository), *args],
                capture_output=True,
                check=False,
                timeout=self._timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None


def _text(value: object, limit: int) -> str | None:
    """A non-empty string from Gitleaks output, cut to ``limit`` characters."""
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()[:limit]


def _timestamp(value: object) -> datetime | None:
    """Gitleaks' commit date (RFC 3339), or None when absent or unreadable."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None
