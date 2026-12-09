"""The Sentinel API client.

    from sentinel_sdk import SentinelClient

    with SentinelClient("https://sentinel.example.com", token="snt_...") as sentinel:
        scan = sentinel.scans.start("payments-service")
        scan = sentinel.scans.wait(scan.id)
        for finding in sentinel.findings.iter(repository="payments-service", status="discovered"):
            print(finding.severity, finding.location)

Use a personal API key as the token (see "API keys" in the Sentinel README). The client
refuses to send a token over plain HTTP except to localhost.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import urlsplit

import httpx

from sentinel_sdk import errors
from sentinel_sdk.models import Finding, Page, Scan, Target, User

__all__ = ["SentinelClient"]

USER_AGENT = "sentinel-sdk/0.1.0"
API_PREFIX = "/api/v1"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
PAGE_SIZE = 200

_ERRORS: dict[int, type[errors.ApiError]] = {
    401: errors.Unauthorized,
    403: errors.Forbidden,
    404: errors.NotFound,
    409: errors.Conflict,
    422: errors.ValidationFailed,
}


def _clean(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


class SentinelClient:
    """A connection to one Sentinel server. Thread-safe like ``httpx.Client``."""

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        *,
        timeout: float = 30.0,
        http: httpx.Client | None = None,
    ) -> None:
        """``http`` replaces the underlying client, e.g. for proxies or tests."""
        if not base_url:
            raise errors.ConfigurationError(
                "base_url is required, e.g. https://sentinel.example.com"
            )
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise errors.ConfigurationError("base_url must be an http(s) URL with a host")
        if token and parts.scheme == "http" and parts.hostname not in LOCAL_HOSTS:
            raise errors.ConfigurationError(
                "refusing to send a token over plain HTTP; use https:// (localhost is allowed)"
            )
        self._owns_http = http is None
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if http is None:
            http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers=headers)
        else:
            http.headers.update(headers)
        self._http = http
        self.targets = Targets(self)
        self.scans = Scans(self)
        self.findings = Findings(self)
        self.governance = Governance(self)

    @classmethod
    def from_env(cls, **kwargs: Any) -> SentinelClient:
        """Read ``SENTINEL_URL`` and ``SENTINEL_TOKEN``, like the command-line client."""
        url = os.environ.get("SENTINEL_URL", "")
        if not url:
            raise errors.ConfigurationError("set SENTINEL_URL")
        return cls(url, os.environ.get("SENTINEL_TOKEN") or None, **kwargs)

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> SentinelClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def me(self) -> User:
        """The user the token belongs to."""
        return User.from_json(self.request("GET", "/auth/me"))

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Call ``/api/v1{path}`` and return the decoded JSON (None for 204).

        Raises an ``ApiError`` subclass for error statuses. Use it for endpoints the SDK
        has no method for yet.
        """
        response = self._raw(method, path, **kwargs)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def _raw(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._http.request(method, f"{API_PREFIX}{path}", **kwargs)
        except httpx.HTTPError as exc:
            raise errors.SentinelError(f"could not reach Sentinel: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise _error(response)
        return response


def _error(response: httpx.Response) -> errors.ApiError:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, str):
        message = detail
    elif isinstance(detail, list):
        message = "; ".join(
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:])}: {item.get('msg')}"
            for item in detail
            if isinstance(item, dict)
        )
    else:
        message = f"HTTP {response.status_code}"
    status = response.status_code
    if status == 429:
        retry = response.headers.get("Retry-After", "")
        return errors.RateLimited(status, detail, message, int(retry) if retry.isdigit() else None)
    return _ERRORS.get(status, errors.ApiError)(status, detail, message)


class _Resource:
    def __init__(self, client: SentinelClient) -> None:
        self._client = client


class Targets(_Resource):
    def list(self) -> list[Target]:
        return [Target.from_json(item) for item in self._client.request("GET", "/targets")["items"]]

    def get(self, target_id: str) -> Target:
        return Target.from_json(self._client.request("GET", f"/targets/{target_id}"))

    def create(
        self, target_id: str, provider: str, url: str, default_branch: str | None = None
    ) -> Target:
        body = {"id": target_id, "provider": provider, "url": url, "default_branch": default_branch}
        return Target.from_json(self._client.request("POST", "/targets", json=body))

    def update(self, target_id: str, **changes: Any) -> Target:
        """Change ``provider``, ``url`` or ``default_branch``."""
        return Target.from_json(
            self._client.request("PATCH", f"/targets/{target_id}", json=changes)
        )

    def delete(self, target_id: str) -> None:
        self._client.request("DELETE", f"/targets/{target_id}")


class Scans(_Resource):
    def start(
        self,
        target_id: str,
        *,
        scanners: list[str] | None = None,
        scan_history: bool = False,
        branch: str | None = None,
        exposure: str | None = None,
        high_impact_resource: bool = False,
    ) -> Scan:
        """Start a scan. ``exposure`` None lets Sentinel detect it."""
        body: dict[str, Any] = {
            "target_id": target_id,
            "options": _clean({"scan_history": scan_history, "branch": branch}),
            "high_impact_resource": high_impact_resource,
        }
        if scanners is not None:
            body["scanners"] = scanners
        if exposure is not None:
            body["exposure"] = exposure
        accepted = self._client.request("POST", "/scans", json=body)
        return self.get(accepted["scan_id"])

    def get(self, scan_id: str) -> Scan:
        return Scan.from_json(self._client.request("GET", f"/scans/{scan_id}"))

    def list(
        self,
        *,
        target_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[Scan]:
        data = self._client.request(
            "GET",
            "/scans",
            params=_clean(
                {"target_id": target_id, "status": status, "limit": limit, "offset": offset}
            ),
        )
        return Page([Scan.from_json(item) for item in data["items"]], data["total"], limit, offset)

    def cancel(self, scan_id: str) -> Scan:
        return Scan.from_json(self._client.request("POST", f"/scans/{scan_id}/cancel"))

    def wait(
        self,
        scan_id: str,
        *,
        timeout: float = 600.0,
        poll_interval: float = 2.0,
        raise_on_failure: bool = True,
        sleep: Callable[[float], None] = time.sleep,
    ) -> Scan:
        """Poll until the scan finishes.

        Raises ``ScanTimeout`` after ``timeout`` seconds (the scan keeps running), and
        ``ScanFailed`` if it failed or was cancelled, unless ``raise_on_failure`` is off.
        """
        deadline = time.monotonic() + timeout
        while True:
            scan = self.get(scan_id)
            if scan.finished:
                if raise_on_failure and scan.status != "completed":
                    raise errors.ScanFailed(scan)
                return scan
            if time.monotonic() >= deadline:
                raise errors.ScanTimeout(f"scan {scan_id} still {scan.status} after {timeout:g}s")
            sleep(poll_interval)


class Findings(_Resource):
    def list(
        self,
        *,
        severity: str | None = None,
        status: str | None = None,
        source: str | None = None,
        repository: str | None = None,
        owner: str | None = None,
        q: str | None = None,
        limit: int = 50,
        offset: int = 0,
        **filters: Any,
    ) -> Page[Finding]:
        """One page of findings, newest first. Extra keyword filters are passed through."""
        params = _clean(
            {
                "severity": severity,
                "status": status,
                "source": source,
                "repository": repository,
                "owner": owner,
                "q": q,
                "limit": limit,
                "offset": offset,
                **filters,
            }
        )
        data = self._client.request("GET", "/findings", params=params)
        return Page(
            [Finding.from_json(item) for item in data["items"]],
            data["total"],
            data["limit"],
            data["offset"],
        )

    def iter(self, **filters: Any) -> Iterator[Finding]:
        """Every matching finding, fetching pages of 200 as it goes."""
        offset = 0
        while True:
            page = self.list(**filters, limit=PAGE_SIZE, offset=offset)
            yield from page.items
            if not page.has_more or not page.items:
                return
            offset += len(page.items)

    def get(self, finding_id: str) -> Finding:
        return Finding.from_json(self._client.request("GET", f"/findings/{finding_id}"))

    def summary(self, *, target_id: str | None = None) -> dict[str, Any]:
        return self._client.request(
            "GET", "/findings/summary", params=_clean({"target_id": target_id})
        )

    def set_status(self, finding_id: str, status: str, comment: str | None = None) -> Finding:
        body = _clean({"status": status, "comment": comment})
        return Finding.from_json(
            self._client.request("PATCH", f"/findings/{finding_id}/status", json=body)
        )

    def set_owner(self, finding_id: str, owner: str | None) -> Finding:
        return Finding.from_json(
            self._client.request("PATCH", f"/findings/{finding_id}/owner", json={"owner": owner})
        )

    def add_note(self, finding_id: str, note: str) -> dict[str, Any]:
        return self._client.request("POST", f"/findings/{finding_id}/notes", json={"note": note})

    def events(self, finding_id: str) -> list[dict[str, Any]]:
        return self._client.request("GET", f"/findings/{finding_id}/events")["items"]

    def related(self, finding_id: str) -> Page[Finding]:
        """Other findings of the same secret value (context analysis)."""
        data = self._client.request("GET", f"/findings/{finding_id}/related")
        items = [Finding.from_json(item) for item in data["items"]]
        return Page(items, data["total"], len(items), 0)

    def remediation(self, finding_id: str) -> dict[str, Any]:
        return self._client.request("GET", f"/findings/{finding_id}/remediation")

    def export_csv(self, **filters: Any) -> str:
        """The CSV report of matching findings, as text."""
        response = self._client._raw("GET", "/findings/export", params=_clean(filters))
        return response.text


class Governance(_Resource):
    def report(self) -> dict[str, Any]:
        """Every enabled policy, evaluated now."""
        return self._client.request("GET", "/governance/report")

    def policies(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/governance/policies")["items"]
