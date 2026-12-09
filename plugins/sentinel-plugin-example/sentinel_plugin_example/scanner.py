"""A scanner plugin: secret-looking assignments in .env files.

It does not import Sentinel: a scanner is any object with ``scan(scan_input)`` that
returns dicts shaped like Sentinel's ``ScanResult``. ``scan_input.extra["repository_path"]``
is the checkout being scanned. The secret value itself is never returned.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

SECRET_NAME = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_?KEY|CREDENTIAL)", re.I)
ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")
PLACEHOLDER = re.compile(r"^(|changeme|change_me|example|xxx+|\*+|<[^>]*>|\$\{[^}]*\})$", re.I)
SKIPPED_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}
SAMPLE_SUFFIXES = (".example", ".sample", ".template", ".dist")
MAX_FILE_BYTES = 256 * 1024


def _env_files(root: Path):  # type: ignore[no-untyped-def]
    for directory, subdirs, files in os.walk(root):
        subdirs[:] = [name for name in subdirs if name not in SKIPPED_DIRS]
        for name in files:
            if (name == ".env" or name.startswith(".env.")) and not name.endswith(SAMPLE_SUFFIXES):
                yield Path(directory) / name


class DotenvScanner:
    """Reports ``NAME=value`` lines in .env files whose NAME looks like a secret."""

    def scan(self, scan_input: Any) -> list[dict[str, Any]]:
        root = Path(scan_input.extra["repository_path"])
        results = []
        for path in _env_files(root):
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), start=1):
                match = ASSIGNMENT.match(line)
                if match is None or not SECRET_NAME.search(match.group(1)):
                    continue
                if PLACEHOLDER.match(match.group(2).strip("\"'")):
                    continue
                results.append(
                    {
                        "secret_type": "generic_password",
                        "source": scan_input.target_id,
                        "location": f"{path.relative_to(root).as_posix()}:{number}",
                        "confidence": 0.6,
                        "metadata": {
                            "scanner_name": "dotenv",
                            "scanner_version": "0.1.0",
                            "detection_method": "dotenv-secret-assignment",
                        },
                    }
                )
        return results
