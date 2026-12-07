"""Custom detection rules (#136): the domain model and its validation.

Rules run inside Gitleaks, which compiles regexes with Go's RE2 engine. RE2 has no
lookarounds, backreferences or atomic groups (and so no catastrophic backtracking), so
a regex using them would make every scan fail. Validation rejects them up front, using
Python's ``re`` to check the rest of the syntax.
"""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

RULE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
RULE_ID_PREFIX = "sentinel-custom-"
MAX_REGEX_LENGTH = 1000
MAX_KEYWORDS = 10
_KEYWORD = re.compile(r"^[a-z0-9_.-]{2,50}$")
# Constructs Go's RE2 rejects.
_UNSUPPORTED = (
    (re.compile(r"\(\?[=!]"), "lookahead"),
    (re.compile(r"\(\?<[=!]"), "lookbehind"),
    (re.compile(r"\(\?>"), "atomic groups"),
    (re.compile(r"\(\?P=|\\[1-9]|\\k<"), "backreferences"),
    (re.compile(r"[*+?}][+]"), "possessive quantifiers"),
)


def validate_regex(value: str) -> str:
    if not value.strip():
        raise ValueError("regex must not be empty")
    if len(value) > MAX_REGEX_LENGTH:
        raise ValueError(f"regex must be at most {MAX_REGEX_LENGTH} characters")
    for pattern, name in _UNSUPPORTED:
        if pattern.search(value):
            raise ValueError(f"regex uses {name}, which Gitleaks (Go RE2) does not support")
    try:
        compiled = re.compile(value)
    except re.error as exc:
        raise ValueError(f"invalid regex: {exc.msg}") from None
    if compiled.search("") is not None:
        raise ValueError("regex must not match empty text")
    return value


def validate_keywords(value: list[str]) -> list[str]:
    keywords = sorted({item.strip().lower() for item in value if item.strip()})
    if len(keywords) > MAX_KEYWORDS:
        raise ValueError(f"at most {MAX_KEYWORDS} keywords")
    for keyword in keywords:
        if not _KEYWORD.fullmatch(keyword):
            raise ValueError(f"keyword {keyword!r} must be 2-50 letters, digits, '_', '.' or '-'")
    return keywords


class DetectionRule(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    id: str
    description: str = Field(min_length=1, max_length=200)
    regex: str
    keywords: list[str] = Field(default_factory=list)
    entropy: float | None = Field(default=None, ge=0.0, le=8.0)
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not RULE_ID_PATTERN.fullmatch(value):
            raise ValueError(
                "rule id must be 2-64 lowercase letters, digits or '-' "
                "and start with a letter or digit"
            )
        return value

    @field_validator("regex")
    @classmethod
    def check_regex(cls, value: str) -> str:
        return validate_regex(value)

    @field_validator("keywords")
    @classmethod
    def check_keywords(cls, value: list[str]) -> list[str]:
        return validate_keywords(value)

    @property
    def gitleaks_id(self) -> str:
        """The rule's id in Gitleaks reports, and so in findings' detection method."""
        return RULE_ID_PREFIX + self.id
