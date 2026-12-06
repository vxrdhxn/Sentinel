"""Gitleaks configuration with the custom rules (#136).

The generated config extends Gitleaks' built-in rules (or the config named by
``GITLEAKS_CONFIG``, so an operator's own config keeps working) and adds each enabled
custom rule. Strings are written as TOML basic strings, whose escapes match JSON's.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable

from backend.app.rules.models import DetectionRule


def _string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def build_gitleaks_config(rules: Iterable[DetectionRule]) -> str | None:
    """TOML for Gitleaks' ``--config``, or None when no enabled custom rule exists."""
    enabled = [rule for rule in rules if rule.enabled]
    if not enabled:
        return None
    base = os.environ.get("GITLEAKS_CONFIG")
    lines = ['title = "Sentinel custom rules"', "", "[extend]"]
    lines.append(f"path = {_string(base)}" if base else "useDefault = true")
    for rule in sorted(enabled, key=lambda item: item.id):
        lines += [
            "",
            "[[rules]]",
            f"id = {_string(rule.gitleaks_id)}",
            f"description = {_string(rule.description)}",
            f"regex = {_string(rule.regex)}",
        ]
        if rule.keywords:
            lines.append("keywords = [" + ", ".join(_string(k) for k in rule.keywords) + "]")
        if rule.entropy is not None:
            lines.append(f"entropy = {rule.entropy}")
    return "\n".join(lines) + "\n"
