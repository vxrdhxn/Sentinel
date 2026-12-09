"""What the API returns, as small read-only objects.

Each model keeps the full JSON it was built from in ``raw``, so fields added to the API
later are reachable before the SDK names them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Generic, TypeVar

T = TypeVar("T")


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Target:
    id: str
    provider: str
    url: str
    default_branch: str | None
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Target:
        return cls(data["id"], data["provider"], data["url"], data.get("default_branch"), data)


@dataclass(frozen=True)
class Scan:
    id: str
    target_id: str
    status: str
    finding_count: int
    error: str | None
    created_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
    exposure: str | None
    raw: dict[str, Any] = field(repr=False, compare=False)

    @property
    def finished(self) -> bool:
        return self.status in ("completed", "failed", "cancelled")

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Scan:
        finished = data.get("completed_at") or data.get("failed_at") or data.get("cancelled_at")
        return cls(
            id=data["scan_id"],
            target_id=data["target_id"],
            status=data["status"],
            finding_count=int(data.get("finding_count") or 0),
            error=data.get("error"),
            created_at=_time(data.get("created_at")),
            started_at=_time(data.get("started_at")),
            finished_at=_time(finished),
            exposure=data.get("exposure"),
            raw=data,
        )


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    status: str
    risk_score: float | None
    secret_type: str | None
    source: str
    repository: str
    file_path: str | None
    line_number: int | None
    owner: str | None
    confidence: float
    created_at: datetime | None
    raw: dict[str, Any] = field(repr=False, compare=False)

    @property
    def location(self) -> str:
        if self.file_path is None:
            return self.repository
        suffix = f":{self.line_number}" if self.line_number is not None else ""
        return f"{self.file_path}{suffix}"

    @property
    def is_open(self) -> bool:
        return self.status in ("discovered", "confirmed")

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Finding:
        return cls(
            id=data["id"],
            severity=data["severity"],
            status=data["status"],
            risk_score=data.get("risk_score"),
            secret_type=data.get("secret_type"),
            source=data["source"],
            repository=data["repository"],
            file_path=data.get("file_path"),
            line_number=data.get("line_number"),
            owner=data.get("owner"),
            confidence=float(data.get("confidence") or 0),
            created_at=_time(data.get("created_at")),
            raw=data,
        )


@dataclass(frozen=True)
class Page(Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int

    @property
    def has_more(self) -> bool:
        return self.offset + len(self.items) < self.total


@dataclass(frozen=True)
class User:
    id: str
    email: str
    role: str
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> User:
        return cls(data["id"], data["email"], data["role"], data)
