"""Scanning text that is not in a Git repository (cluster objects, S3 objects, metadata).

Each text is written to a private temporary directory, scanned with Gitleaks (built-in and
custom rules) and deleted, so detection and confidence work as for Git.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from backend.app.analysis.context import value_fingerprint
from backend.app.config import settings
from backend.app.rules.gitleaks_config import build_gitleaks_config
from backend.app.rules.models import DetectionRule
from backend.app.scanners.confidence import is_generic_rule, score_confidence
from backend.app.scanners.git.scanner import map_secret_type
from backend.app.scanners.models import ScannerMetadata, ScanResult


@dataclass(frozen=True)
class ScannedText:
    """Text for Gitleaks, and where it came from."""

    location: str
    content: str


def scan_texts(
    texts: Iterable[ScannedText],
    *,
    target_id: str,
    scanner_name: str,
    custom_rules: Sequence[DetectionRule] = (),
    gitleaks_path: str | None = None,
) -> list[ScanResult]:
    """Secrets in ``texts``, located as ``<location>:<line>``.

    ``texts`` is consumed one at a time, so a generator keeps only one text in memory.
    """
    executable = gitleaks_path or shutil.which("gitleaks")
    if executable is None:
        raise RuntimeError("gitleaks executable not found")
    with tempfile.TemporaryDirectory(prefix="sentinel-texts-") as workdir:
        root = Path(workdir) / "objects"
        files: dict[str, str] = {}
        for index, text in enumerate(texts):
            # Short safe names on disk; the real location is kept in memory.
            relative = f"{index:06d}/{quote(text.location.rsplit('/', 1)[-1], safe='')[-100:]}"
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text.content, encoding="utf-8")
            files[relative] = text.location
        if not files:
            return []
        command = [
            executable,
            "dir",
            ".",
            "--report-format",
            "json",
            "--report-path",
            "-",
            "--no-banner",
        ]
        config = build_gitleaks_config(custom_rules)
        if config is not None:
            config_path = Path(workdir) / "gitleaks.toml"
            config_path.write_text(config, encoding="utf-8")
            command += ["--config", str(config_path)]
        try:
            process = subprocess.run(
                command,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
                timeout=settings.scan_timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            raise TimeoutError("scan timed out") from None
    if process.returncode not in (0, 1):
        raise RuntimeError("gitleaks scan failed")
    detections = json.loads(process.stdout) if process.stdout.strip() else []

    results = []
    for detection in detections:
        relative = str(detection.get("File", "")).replace("\\", "/").removeprefix("./")
        location = files.get(relative)
        if location is None:
            continue
        rule_id = str(detection.get("RuleID", "unknown"))
        entropy = detection.get("Entropy") or None
        confidence = score_confidence(
            rule_id,
            detection.get("Secret") or detection.get("Match"),
            location,
            float(entropy) if isinstance(entropy, int | float) else None,
        )
        line = detection.get("StartLine")
        results.append(
            ScanResult(
                secret_type=map_secret_type(rule_id),
                source=target_id,
                location=f"{location}:{line}" if isinstance(line, int) else location,
                confidence=confidence,
                metadata=ScannerMetadata(scanner_name=scanner_name, detection_method=rule_id),
                present_in_current_tree=True,
                value_fingerprint=value_fingerprint(detection.get("Secret") or None),
            )
        )
    return _prefer_specific(results)


def _prefer_specific(results: list[ScanResult]) -> list[ScanResult]:
    """Drop a generic rule's match where a provider-specific rule matched the same line.

    Gitleaks reports both ``github-pat`` and ``generic-api-key`` for a GitHub token in
    ``GITHUB_TOKEN=...``; one finding of the right type is what a reviewer needs.
    """
    specific = {
        item.location for item in results if not is_generic_rule(item.metadata.detection_method)
    }
    return [
        item
        for item in results
        if not is_generic_rule(item.metadata.detection_method) or item.location not in specific
    ]
