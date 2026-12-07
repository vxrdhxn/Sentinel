"""Confidence that a detection is a real secret (#133).

Gitleaks reports every match the same way, so a placeholder in a test fixture and a live
AWS key used to get the same confidence (1.0), and the same risk. This scorer lowers
confidence for the usual false-positive signals:

- generic rules (``generic-api-key`` and the like) match far more than provider-specific
  ones (an AWS key ID or a GitHub token has a fixed, checkable shape);
- values that look like placeholders: ``example``, ``changeme``, ``xxxx``, ``${VAR}``,
  repeated characters...;
- files that hold samples rather than configuration: tests, fixtures, examples, docs;
- low Shannon entropy, for generic rules (Gitleaks reports it as ``Entropy``).

It is deterministic, so a score can be explained and tested. The secret value is only
inspected here, in memory; it is never stored, logged or returned.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

MIN_CONFIDENCE = 0.05

# Rules whose names say they are not tied to a provider's token format.
_GENERIC_RULE = re.compile(r"generic|password|secret|token$|api-key$|credential", re.IGNORECASE)
_SPECIFIC_EXCEPTIONS = re.compile(r"private-key|aws|github|gitlab|slack|stripe|gcp|azure|jwt")

_PLACEHOLDER = re.compile(
    r"example|sample|dummy|placeholder|changeme|change_me|your[_-]|redacted|fake|"
    r"xxxx|\*\*\*\*|<[^>]+>|\$\{[^}]+\}|\{\{[^}]+\}\}|%\([^)]+\)s|^test|test$",
    re.IGNORECASE,
)
_SAMPLE_PATH = re.compile(
    r"(^|/)(tests?|specs?|__tests__|fixtures?|examples?|samples?|docs?|testdata|mocks?)(/|$)"
    r"|(^|/)test_[^/]*$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$|\.(md|rst|txt|adoc)$"
    r"|\.example$|\.sample$|\.template$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ConfidenceSignals:
    """What the score was based on; contains no secret material."""

    generic_rule: bool
    placeholder: bool
    sample_file: bool
    low_entropy: bool


def shannon_entropy(value: str) -> float:
    """Bits per character."""
    if not value:
        return 0.0
    counts = Counter(value)
    return -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())


def is_generic_rule(rule_id: str) -> bool:
    return bool(_GENERIC_RULE.search(rule_id)) and not _SPECIFIC_EXCEPTIONS.search(rule_id)


def looks_like_placeholder(secret: str) -> bool:
    if _PLACEHOLDER.search(secret):
        return True
    stripped = secret.strip("\"' ")
    # "aaaaaaaa", "00000000": one character repeated
    return len(stripped) >= 4 and len(set(stripped)) <= 2


def signals(
    rule_id: str,
    secret: str | None,
    file_path: str | None,
    entropy: float | None = None,
) -> ConfidenceSignals:
    generic = is_generic_rule(rule_id)
    measured = entropy if entropy is not None else (shannon_entropy(secret) if secret else None)
    return ConfidenceSignals(
        generic_rule=generic,
        placeholder=bool(secret) and looks_like_placeholder(secret or ""),
        sample_file=bool(file_path) and bool(_SAMPLE_PATH.search(file_path or "")),
        low_entropy=generic and measured is not None and measured < 3.0,
    )


def score_confidence(
    rule_id: str,
    secret: str | None,
    file_path: str | None,
    entropy: float | None = None,
) -> float:
    """Confidence in [MIN_CONFIDENCE, 1.0], rounded to two decimals."""
    found = signals(rule_id, secret, file_path, entropy)
    confidence = 0.6 if found.generic_rule else 0.95
    if found.placeholder:
        confidence *= 0.3
    if found.sample_file:
        confidence *= 0.7
    if found.low_entropy:
        confidence *= 0.7
    return round(max(MIN_CONFIDENCE, min(1.0, confidence)), 2)
