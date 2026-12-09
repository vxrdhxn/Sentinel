"""Reporting a scan's outcome to the Git platform as a commit status.

The status appears on the commit and on its pull request, so a team sees "Sentinel: no
secrets found" or "Sentinel: 2 secrets of high severity or above" without leaving the
platform, and can require it before merging (branch protection).

Only the platforms' fixed API hosts are called, with the token configured for that
platform. A token is sent only in the Authorization (GitHub, Bitbucket) or PRIVATE-TOKEN
(GitLab) header, never logged, and errors are recorded by status code or type only.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum

import httpx
from pydantic import SecretStr

from backend.app.config import settings
from backend.app.integrations.events import Platform

logger = logging.getLogger(__name__)

STATUS_CONTEXT = "sentinel/secrets"
STATUS_NAME = "Sentinel secret scan"
MAX_DESCRIPTION = 140
USER_AGENT = "Sentinel-platform-checks"


class CheckState(StrEnum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"


_GITLAB_STATES = {
    CheckState.PENDING: "running",
    CheckState.SUCCESS: "success",
    CheckState.FAILURE: "failed",
    CheckState.ERROR: "failed",
}
_BITBUCKET_STATES = {
    CheckState.PENDING: "INPROGRESS",
    CheckState.SUCCESS: "SUCCESSFUL",
    CheckState.FAILURE: "FAILED",
    CheckState.ERROR: "FAILED",
}


@dataclass(frozen=True)
class StatusReport:
    platform: Platform
    status_path: str
    commit: str
    state: CheckState
    description: str
    target_url: str | None = None


@dataclass(frozen=True)
class ReportResult:
    ok: bool
    error: str | None = None


def token_for(platform: Platform) -> SecretStr | None:
    return {
        Platform.GITHUB: settings.github_token,
        Platform.GITLAB: settings.gitlab_token,
        Platform.BITBUCKET: settings.bitbucket_token,
    }[platform]


def _request(report: StatusReport, token: str) -> tuple[str, dict[str, str], dict[str, str]]:
    description = report.description[:MAX_DESCRIPTION]
    if report.platform is Platform.GITHUB:
        body = {"state": report.state.value, "context": STATUS_CONTEXT, "description": description}
        if report.target_url:
            body["target_url"] = report.target_url
        return (
            f"https://api.github.com/repos/{report.status_path}/statuses/{report.commit}",
            {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
            body,
        )
    if report.platform is Platform.GITLAB:
        body = {
            "state": _GITLAB_STATES[report.state],
            "name": STATUS_CONTEXT,
            "description": description,
        }
        if report.target_url:
            body["target_url"] = report.target_url
        return (
            f"https://gitlab.com/api/v4/projects/{report.status_path}/statuses/{report.commit}",
            {"PRIVATE-TOKEN": token},
            body,
        )
    body = {
        "state": _BITBUCKET_STATES[report.state],
        "key": STATUS_CONTEXT,
        "name": STATUS_NAME,
        "description": description,
    }
    # Bitbucket requires a link; the commit itself is used when Sentinel has no URL.
    body["url"] = report.target_url or (
        f"https://bitbucket.org/{report.status_path}/commits/{report.commit}"
    )
    return (
        f"https://api.bitbucket.org/2.0/repositories/{report.status_path}"
        f"/commit/{report.commit}/statuses/build",
        {"Authorization": f"Bearer {token}"},
        body,
    )


class StatusReporter:
    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._transport = transport
        self._timeout = timeout_seconds

    def report(self, report: StatusReport) -> ReportResult:
        """Send one status. Never raises; a missing token is reported as an error."""
        token = token_for(report.platform)
        if token is None:
            return ReportResult(False, "no token configured")
        url, headers, body = _request(report, token.get_secret_value())
        try:
            with httpx.Client(
                timeout=self._timeout or settings.platform_status_timeout_seconds,
                follow_redirects=False,
                transport=self._transport,
                headers={"User-Agent": USER_AGENT},
            ) as client:
                response = client.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            logger.warning(
                "Reporting a %s status failed (%s)", report.platform.value, type(exc).__name__
            )
            return ReportResult(False, type(exc).__name__)
        if response.status_code >= 300:
            logger.warning(
                "Reporting a %s status got HTTP %d", report.platform.value, response.status_code
            )
            return ReportResult(False, f"HTTP {response.status_code}")
        return ReportResult(True)
