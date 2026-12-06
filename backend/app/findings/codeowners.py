"""Finding owners from the scanned repository's CODEOWNERS file (#131).

Follows GitHub's rules (https://docs.github.com/articles/about-code-owners):

- the file is read from ``.github/CODEOWNERS``, ``CODEOWNERS`` or ``docs/CODEOWNERS``,
  first one found, at ``HEAD`` (scans clone without checking files out);
- each line is a gitignore-style pattern followed by owners; ``#`` starts a comment;
- the last matching line wins, and a matching line without owners means "no owner".

The file comes from the repository being scanned, so it is untrusted: it is size-capped,
read with a timeout, and anything unparsable is skipped rather than failing the scan.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
# GitHub ignores CODEOWNERS files over 3 MB.
MAX_CODEOWNERS_BYTES = 3 * 1024 * 1024
GIT_TIMEOUT_SECONDS = 10
_OWNER = re.compile(r"^(@[A-Za-z0-9][A-Za-z0-9._/-]*|[^@\s]+@[^@\s]+\.[^@\s]+)$")


@dataclass(frozen=True)
class CodeOwnersRule:
    pattern: str
    regex: re.Pattern[str]
    owners: tuple[str, ...]


class CodeOwners:
    def __init__(self, rules: list[CodeOwnersRule]) -> None:
        self.rules = rules

    @classmethod
    def parse(cls, text: str) -> CodeOwners:
        rules = []
        for line in text.splitlines():
            rule = _parse_line(line)
            if rule is not None:
                rules.append(rule)
        return cls(rules)

    def owners_for(self, path: str) -> tuple[str, ...]:
        """Owners of ``path`` (relative to the repository root); empty if nobody owns it."""
        normalized = path.replace("\\", "/").lstrip("/")
        for rule in reversed(self.rules):
            if rule.regex.match(normalized):
                return rule.owners
        return ()


def _parse_line(line: str) -> CodeOwnersRule | None:
    # Escaped "\#" and "\ " are literal; everything after an unescaped "#" is a comment.
    stripped = re.sub(r"(?<!\\)#.*$", "", line).strip()
    if not stripped:
        return None
    tokens = re.split(r"(?<!\\)\s+", stripped)
    pattern = tokens[0].replace("\\#", "#").replace("\\ ", " ")
    owners = tuple(token for token in tokens[1:] if _OWNER.match(token))
    if len(owners) != len(tokens) - 1:
        return None  # GitHub ignores lines with invalid owners
    try:
        regex = _pattern_to_regex(pattern)
    except re.error:
        return None
    return CodeOwnersRule(pattern=pattern, regex=regex, owners=owners)


def _pattern_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a CODEOWNERS (gitignore-style) pattern into a regex over relative paths."""
    if pattern.startswith("!") or pattern.startswith("[") and pattern.endswith("]"):
        raise re.error("unsupported pattern")  # negation and leading brackets are not allowed

    anchored = pattern.startswith("/") or "/" in pattern.rstrip("/")
    directory = pattern.endswith("/")
    body = pattern.strip("/")
    if body == "*":
        return re.compile(r".*")

    parts = []
    index = 0
    while index < len(body):
        char = body[index]
        if body.startswith("**/", index):
            parts.append(r"(?:.*/)?")
            index += 3
        elif body.startswith("/**", index) and index + 3 == len(body):
            parts.append(r"/.*")
            index += 3
        elif char == "*":
            parts.append(r"[^/]*")
            index += 1
        elif char == "?":
            parts.append(r"[^/]")
            index += 1
        else:
            parts.append(re.escape(char))
            index += 1
    core = "".join(parts)

    prefix = "" if anchored else r"(?:.*/)?"
    last_segment = body.rsplit("/", 1)[-1]
    if directory:
        suffix = r"/.*"  # "apps/": everything inside a directory named apps
    elif "*" in last_segment and last_segment != "**":
        suffix = ""  # "docs/*": direct children only, unlike gitignore
    else:
        suffix = r"(?:/.*)?"  # the file itself, or everything inside the directory
    return re.compile(f"^{prefix}{core}{suffix}$")


def read_codeowners(repository: Path, git: str | None = None) -> CodeOwners | None:
    """Read and parse the repository's CODEOWNERS at HEAD; None if it has none."""
    git = git or shutil.which("git")
    if git is None:
        return None
    for location in CODEOWNERS_LOCATIONS:
        try:
            process = subprocess.run(
                [git, "-C", str(repository), "cat-file", "-s", f"HEAD:{location}"],
                capture_output=True,
                check=False,
                timeout=GIT_TIMEOUT_SECONDS,
            )
            if process.returncode != 0:
                continue
            if int(process.stdout.strip() or 0) > MAX_CODEOWNERS_BYTES:
                logger.warning("Ignoring %s: larger than %d bytes", location, MAX_CODEOWNERS_BYTES)
                return None
            content = subprocess.run(
                [git, "-C", str(repository), "show", f"HEAD:{location}"],
                capture_output=True,
                check=False,
                timeout=GIT_TIMEOUT_SECONDS,
            )
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            logger.warning("Could not read CODEOWNERS (%s)", type(exc).__name__)
            return None
        if content.returncode != 0:
            return None
        return CodeOwners.parse(content.stdout.decode("utf-8", errors="replace"))
    return None


def format_owners(owners: tuple[str, ...], max_length: int) -> str | None:
    """Owners as one space-separated value that fits ``max_length``; None if there are none."""
    kept: list[str] = []
    for owner in owners:
        candidate = " ".join([*kept, owner])
        if len(candidate) > max_length:
            break
        kept.append(owner)
    return " ".join(kept) or None
