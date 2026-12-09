"""Reporting commit statuses to GitHub, GitLab and Bitbucket."""

import json

import httpx
import pytest
from pydantic import SecretStr

from backend.app.config import settings
from backend.app.integrations.events import Platform
from backend.app.integrations.statuses import CheckState, StatusReport, StatusReporter

SHA = "c" * 40
TOKEN = "platform-token-value"


@pytest.fixture(autouse=True)
def tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("github_token", "gitlab_token", "bitbucket_token"):
        monkeypatch.setattr(settings, name, SecretStr(TOKEN))


def send(report: StatusReport, status: int = 201):  # type: ignore[no-untyped-def]
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status)

    result = StatusReporter(transport=httpx.MockTransport(handler)).report(report)
    return result, requests


def test_github_status() -> None:
    result, [request] = send(
        StatusReport(
            Platform.GITHUB,
            "acme/app",
            SHA,
            CheckState.FAILURE,
            "2 open secrets",
            "https://s/scans/1",
        )
    )

    assert result.ok
    assert str(request.url) == f"https://api.github.com/repos/acme/app/statuses/{SHA}"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {
        "state": "failure",
        "context": "sentinel/secrets",
        "description": "2 open secrets",
        "target_url": "https://s/scans/1",
    }


def test_gitlab_status() -> None:
    result, [request] = send(
        StatusReport(Platform.GITLAB, "42", SHA, CheckState.PENDING, "Scanning")
    )

    assert result.ok
    assert str(request.url) == f"https://gitlab.com/api/v4/projects/42/statuses/{SHA}"
    assert request.headers["PRIVATE-TOKEN"] == TOKEN
    assert json.loads(request.content)["state"] == "running"


def test_bitbucket_status_links_the_commit_without_a_sentinel_url() -> None:
    result, [request] = send(
        StatusReport(Platform.BITBUCKET, "acme/app", SHA, CheckState.SUCCESS, "ok")
    )

    assert result.ok
    assert str(request.url) == (
        f"https://api.bitbucket.org/2.0/repositories/acme/app/commit/{SHA}/statuses/build"
    )
    body = json.loads(request.content)
    assert body["state"] == "SUCCESSFUL"
    assert body["url"] == f"https://bitbucket.org/acme/app/commits/{SHA}"


def test_descriptions_are_cut_to_the_platform_limit() -> None:
    _, [request] = send(StatusReport(Platform.GITHUB, "acme/app", SHA, CheckState.ERROR, "x" * 500))

    assert len(json.loads(request.content)["description"]) == 140


def test_a_refused_report_is_an_error_without_the_token() -> None:
    result, _ = send(StatusReport(Platform.GITHUB, "acme/app", SHA, CheckState.SUCCESS, "ok"), 403)

    assert (result.ok, result.error) == (False, "HTTP 403")


def test_no_token_no_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "github_token", None)

    result, requests = send(
        StatusReport(Platform.GITHUB, "acme/app", SHA, CheckState.SUCCESS, "ok")
    )

    assert (result.ok, result.error) == (False, "no token configured")
    assert requests == []


def test_network_errors_are_reported_by_type() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"could not reach with {TOKEN}")

    result = StatusReporter(transport=httpx.MockTransport(fail)).report(
        StatusReport(Platform.GITHUB, "acme/app", SHA, CheckState.SUCCESS, "ok")
    )

    assert (result.ok, result.error) == (False, "ConnectError")
