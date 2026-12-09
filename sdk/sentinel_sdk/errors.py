"""Errors raised by the Sentinel SDK."""

from __future__ import annotations

from typing import Any


class SentinelError(Exception):
    """Base class for every error the SDK raises."""


class ConfigurationError(SentinelError):
    """The client was set up wrongly (missing URL, token sent over plain HTTP...)."""


class ApiError(SentinelError):
    """The API answered with an error status.

    ``detail`` is the API's ``detail`` field: a message, or for validation errors (422) a
    list of ``{"loc": [...], "msg": ...}`` entries.
    """

    def __init__(self, status: int, detail: Any, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.detail = detail

    def field_errors(self) -> dict[str, str]:
        """For 422 answers: dotted field path -> message, e.g. {"url": "..."}."""
        if not isinstance(self.detail, list):
            return {}
        errors = {}
        for item in self.detail:
            if isinstance(item, dict):
                loc = [str(part) for part in item.get("loc", []) if part not in ("body", "query")]
                errors[".".join(loc)] = str(item.get("msg", ""))
        return errors


class Unauthorized(ApiError):
    """401: missing, invalid, expired or revoked token."""


class Forbidden(ApiError):
    """403: the token's role may not do this."""


class NotFound(ApiError):
    """404."""


class Conflict(ApiError):
    """409: e.g. a duplicate name, or a target with a running scan."""


class ValidationFailed(ApiError):
    """422: the request did not pass validation; see ``field_errors()``."""


class RateLimited(ApiError):
    """429; ``retry_after`` is in seconds when the API sent it."""

    def __init__(self, status: int, detail: Any, message: str, retry_after: int | None) -> None:
        super().__init__(status, detail, message)
        self.retry_after = retry_after


class ScanFailed(SentinelError):
    """``scans.wait`` saw the scan fail or be cancelled."""

    def __init__(self, scan: Any) -> None:
        super().__init__(f"scan {scan.id} {scan.status}: {scan.error or 'no detail'}")
        self.scan = scan


class ScanTimeout(SentinelError):
    """``scans.wait`` gave up before the scan finished. The scan keeps running."""
