from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.app.risk.models import ExposureLevel


class RawSecretType(str, Enum):
    AWS_KEY = "aws_key"
    GITHUB_TOKEN = "github_token"
    SLACK_TOKEN = "slack_token"
    PRIVATE_KEY = "private_key"
    GENERIC_PASSWORD = "generic_password"
    UNKNOWN = "unknown"


class Liveness(str, Enum):
    """Whether a detected credential is accepted by its provider (#156).

    ``unknown``: the check could not tell (network error, rate limit, unexpected answer).
    """

    ACTIVE = "active"
    INACTIVE = "inactive"
    UNKNOWN = "unknown"


class ScanInput(BaseModel):
    """What a scanner receives to perform discovery."""

    target_id: str = Field(..., description="Identifier for the scan target, e.g. repo name")
    content: str = Field(..., description="Raw content to scan")
    source_path: str | None = Field(default=None, description="File path or location")
    extra: dict[str, Any] = Field(default_factory=dict, description="Scanner-specific context")


class ScannerMetadata(BaseModel):
    """Metadata identifying which scanner produced a detection and how."""

    scanner_name: str
    scanner_version: str = "0.1.0"
    detection_method: str


class ScanResult(BaseModel):
    """Normalized output contract for a single detection."""

    secret_type: RawSecretType
    source: str = Field(..., description="Where this was found, e.g. repo name")
    location: str = Field(..., description="File path, line number, or commit ref")
    confidence: float = Field(..., ge=0.0, le=1.0)
    metadata: ScannerMetadata
    present_in_current_tree: bool | None = Field(
        default=None,
        description=(
            "Whether the secret is still in the file at HEAD. False means it is only in "
            "history; None means the scanner cannot tell"
        ),
    )
    liveness: Liveness | None = Field(
        default=None,
        description="Result of asking the provider about the credential; None if not checked",
    )
    exposure: ExposureLevel | None = Field(
        default=None,
        description="Who can read this location, when it differs from the rest of the target",
    )
    # Where the detection came from in Git history, when the scanner knows (context analysis).
    commit: str | None = Field(default=None, max_length=64)
    commit_author: str | None = Field(default=None, max_length=200)
    committed_at: datetime | None = None
    value_fingerprint: str | None = Field(
        default=None,
        description="Keyed hash of the secret value, to link occurrences; never the value",
    )
