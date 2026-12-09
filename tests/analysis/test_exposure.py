"""Exposure analysis: who can read a scanned repository."""

import json

import httpx
import pytest

from backend.app.analysis.exposure import ExposureAnalyzer, ExposureSource
from backend.app.risk.models import ExposureLevel
from backend.app.targets.models import RepositoryProvider, RepositoryTarget


def target(url: str, provider: RepositoryProvider = RepositoryProvider.GITHUB) -> RepositoryTarget:
    return RepositoryTarget(id="repo", provider=provider, url=url)


class FakeApi:
    """Answers provider API calls from a table of URL -> (status, body)."""

    def __init__(self, answers: dict[str, tuple[int, dict]]) -> None:
        self.answers = answers
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        status, body = self.answers.get(str(request.url), (404, {}))
        return httpx.Response(status, content=json.dumps(body).encode())


def analyzer(api: FakeApi | httpx.MockTransport) -> ExposureAnalyzer:
    transport = api if isinstance(api, httpx.MockTransport) else httpx.MockTransport(api)
    return ExposureAnalyzer(enabled=True, timeout_seconds=1, transport=transport)


def test_a_requested_exposure_always_wins() -> None:
    api = FakeApi({})
    result = analyzer(api).assess(target("https://github.com/acme/app.git"), ExposureLevel.PUBLIC)

    assert (result.level, result.source) == (ExposureLevel.PUBLIC, ExposureSource.REQUESTED)
    assert api.requests == []


def test_a_local_repository_is_local() -> None:
    result = analyzer(FakeApi({})).assess(target("/srv/git/app", RepositoryProvider.GENERIC_GIT))

    assert (result.level, result.source) == (ExposureLevel.LOCAL, ExposureSource.DETECTED)


@pytest.mark.parametrize(
    ("url", "api_url", "body", "provider"),
    [
        (
            "https://github.com/acme/app.git",
            "https://api.github.com/repos/acme/app",
            {"private": False},
            RepositoryProvider.GITHUB,
        ),
        (
            "git@github.com:acme/app.git",
            "https://api.github.com/repos/acme/app",
            {"private": False},
            RepositoryProvider.GITHUB,
        ),
        (
            "https://gitlab.com/acme/platform/api.git",
            "https://gitlab.com/api/v4/projects/acme%2Fplatform%2Fapi",
            {"visibility": "public"},
            RepositoryProvider.GITLAB,
        ),
        (
            "https://bitbucket.org/acme/app.git",
            "https://api.bitbucket.org/2.0/repositories/acme/app",
            {"is_private": False},
            RepositoryProvider.BITBUCKET,
        ),
    ],
)
def test_public_repositories_are_detected(
    url: str, api_url: str, body: dict, provider: RepositoryProvider
) -> None:
    api = FakeApi({api_url: (200, body)})

    result = analyzer(api).assess(target(url, provider))

    assert (result.level, result.source) == (ExposureLevel.PUBLIC, ExposureSource.DETECTED)
    assert "anyone can read it" in result.reason
    [request] = api.requests
    assert "Authorization" not in request.headers


def test_a_repository_the_api_does_not_show_is_internal() -> None:
    result = analyzer(FakeApi({})).assess(target("https://github.com/acme/secret-app.git"))

    assert (result.level, result.source) == (ExposureLevel.INTERNAL, ExposureSource.DETECTED)
    assert "private or restricted" in result.reason


def test_an_internal_gitlab_project_is_not_public() -> None:
    api = FakeApi(
        {"https://gitlab.com/api/v4/projects/acme%2Fapp": (200, {"visibility": "internal"})}
    )

    result = analyzer(api).assess(target("https://gitlab.com/acme/app", RepositoryProvider.GITLAB))

    assert result.level is ExposureLevel.INTERNAL


@pytest.mark.parametrize("status", [403, 429, 500])
def test_an_unclear_answer_falls_back_to_the_default(status: int) -> None:
    api = FakeApi({"https://api.github.com/repos/acme/app": (status, {})})

    result = analyzer(api).assess(target("https://github.com/acme/app.git"))

    assert (result.level, result.source) == (ExposureLevel.INTERNAL, ExposureSource.DEFAULT)


def test_network_errors_fall_back_to_the_default() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable")

    result = analyzer(httpx.MockTransport(fail)).assess(target("https://github.com/acme/app"))

    assert result.source is ExposureSource.DEFAULT


def test_unknown_hosts_are_not_contacted() -> None:
    api = FakeApi({})

    result = analyzer(api).assess(
        target("https://git.example.com/acme/app.git", RepositoryProvider.GENERIC_GIT)
    )

    assert result.source is ExposureSource.DEFAULT
    assert api.requests == []


def test_redirects_are_not_followed() -> None:
    api = FakeApi({})
    api.answers["https://api.github.com/repos/acme/app"] = (301, {})

    result = analyzer(api).assess(target("https://github.com/acme/app"))

    assert result.source is ExposureSource.DEFAULT
    assert len(api.requests) == 1


def test_off_means_the_default_without_any_request() -> None:
    api = FakeApi({})
    off = ExposureAnalyzer(enabled=False, transport=httpx.MockTransport(api))

    result = off.assess(target("https://github.com/acme/app"))

    assert result.source is ExposureSource.DEFAULT
    assert "off" in result.reason
    assert api.requests == []
