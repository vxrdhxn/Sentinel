"""Secret validation (#156): providers' answers mapped to liveness, without network access."""

import logging
import subprocess
from pathlib import Path

import httpx
import pytest

from backend.app.config import settings
from backend.app.scanners.git import GitScanner
from backend.app.scanners.liveness import Candidate, LivenessChecker
from backend.app.scanners.models import Liveness, ScanInput

GITHUB_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
GITLAB_TOKEN = "glpat-" + "Xy7Zq2Lm9Pk4Rt6Vw8Sb"
SLACK_TOKEN = "xoxb-" + "1234567890-0987654321-AbCdEfGhIjKlMnOpQrStUvWx"


class FakeProviders:
    """Answers like GitHub, GitLab and Slack, and records what was asked."""

    def __init__(self, answers: dict[str, httpx.Response | Exception]) -> None:
        self.answers = answers
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers[request.url.host]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def checker(self, **kwargs) -> LivenessChecker:  # type: ignore[no-untyped-def]
        return LivenessChecker(transport=httpx.MockTransport(self), **kwargs)


def check(answer: httpx.Response | Exception, rule_id: str, token: str) -> Liveness | None:
    host = {"github": "api.github.com", "gitlab": "gitlab.com", "slack": "slack.com"}[
        rule_id.split("-")[0]
    ]
    providers = FakeProviders({host: answer})
    return providers.checker().check_all([Candidate(rule_id, token)])[0]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (httpx.Response(200, json={"login": "octocat"}), Liveness.ACTIVE),
        (httpx.Response(401, json={"message": "Bad credentials"}), Liveness.INACTIVE),
        (httpx.Response(403, json={"message": "Resource not accessible"}), Liveness.ACTIVE),
        (httpx.Response(403, headers={"x-ratelimit-remaining": "0"}), Liveness.UNKNOWN),
        (httpx.Response(429), Liveness.UNKNOWN),
        (httpx.Response(502), Liveness.UNKNOWN),
        (httpx.ConnectTimeout("timed out"), Liveness.UNKNOWN),
    ],
)
def test_github(answer, expected) -> None:  # type: ignore[no-untyped-def]
    assert check(answer, "github-pat", GITHUB_TOKEN) is expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (httpx.Response(200, json={"username": "dev"}), Liveness.ACTIVE),
        (httpx.Response(401, json={"message": "401 Unauthorized"}), Liveness.INACTIVE),
        (httpx.Response(403, json={"error": "insufficient_scope"}), Liveness.ACTIVE),
        (httpx.Response(429), Liveness.UNKNOWN),
        (httpx.ConnectError("refused"), Liveness.UNKNOWN),
    ],
)
def test_gitlab(answer, expected) -> None:  # type: ignore[no-untyped-def]
    assert check(answer, "gitlab-pat", GITLAB_TOKEN) is expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (httpx.Response(200, json={"ok": True, "team": "acme"}), Liveness.ACTIVE),
        (httpx.Response(200, json={"ok": False, "error": "invalid_auth"}), Liveness.INACTIVE),
        (httpx.Response(200, json={"ok": False, "error": "token_revoked"}), Liveness.INACTIVE),
        (httpx.Response(200, json={"ok": False, "error": "ratelimited"}), Liveness.UNKNOWN),
        (httpx.Response(200, text="<html>"), Liveness.UNKNOWN),
        (httpx.Response(200, json=["unexpected"]), Liveness.UNKNOWN),
        (httpx.Response(503), Liveness.UNKNOWN),
    ],
)
def test_slack(answer, expected) -> None:  # type: ignore[no-untyped-def]
    assert check(answer, "slack-bot-token", SLACK_TOKEN) is expected


def test_requests_go_to_the_provider_with_the_token_as_credential() -> None:
    providers = FakeProviders(
        {
            "api.github.com": httpx.Response(200),
            "gitlab.com": httpx.Response(200),
            "slack.com": httpx.Response(200, json={"ok": True}),
        }
    )
    providers.checker().check_all(
        [
            Candidate("github-pat", GITHUB_TOKEN),
            Candidate("gitlab-pat", GITLAB_TOKEN),
            Candidate("slack-bot-token", SLACK_TOKEN),
        ]
    )
    sent = {(r.method, str(r.url)): r.headers for r in providers.requests}
    assert sent[("GET", "https://api.github.com/user")]["authorization"] == f"Bearer {GITHUB_TOKEN}"
    assert sent[("GET", "https://gitlab.com/api/v4/user")]["private-token"] == GITLAB_TOKEN
    assert sent[("POST", "https://slack.com/api/auth.test")]["authorization"] == (
        f"Bearer {SLACK_TOKEN}"
    )
    # Only in the credential header, never in the URL.
    assert all(GITHUB_TOKEN not in str(r.url) for r in providers.requests)


def test_redirects_are_not_followed() -> None:
    providers = FakeProviders(
        {"api.github.com": httpx.Response(302, headers={"location": "https://evil.example/"})}
    )
    result = providers.checker().check_all([Candidate("github-pat", GITHUB_TOKEN)])
    assert result == [Liveness.UNKNOWN]
    assert len(providers.requests) == 1


def test_unsupported_rules_and_missing_values_are_not_checked() -> None:
    providers = FakeProviders({})
    result = providers.checker().check_all(
        [
            Candidate("aws-access-token", "AKIA" + "IOSFODNN7EXAMPLE"),
            Candidate("generic-api-key", "abc123"),
            Candidate("github-pat", None),
        ]
    )
    assert result == [None, None, None]
    assert providers.requests == []


def test_each_value_is_checked_once() -> None:
    providers = FakeProviders({"api.github.com": httpx.Response(200)})
    result = providers.checker().check_all([Candidate("github-pat", GITHUB_TOKEN)] * 3)
    assert result == [Liveness.ACTIVE] * 3
    assert len(providers.requests) == 1


def test_checks_stop_at_the_limit() -> None:
    providers = FakeProviders({"api.github.com": httpx.Response(401)})
    tokens = [GITHUB_TOKEN[:-1] + str(i) for i in range(5)]
    result = providers.checker(max_checks=2).check_all([Candidate("github-pat", t) for t in tokens])
    assert result == [Liveness.INACTIVE, Liveness.INACTIVE, None, None, None]
    assert len(providers.requests) == 2


def test_the_secret_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    providers = FakeProviders(
        {
            "api.github.com": httpx.ConnectError(f"failed for {GITHUB_TOKEN}"),
            "slack.com": httpx.Response(200, json={"ok": True}),
        }
    )
    candidates = [Candidate("github-pat", GITHUB_TOKEN), Candidate("slack-bot-token", SLACK_TOKEN)]
    providers.checker().check_all(candidates)
    assert "Checked 2 credential(s): 1 active, 0 inactive, 1 unknown" in caplog.text
    assert GITHUB_TOKEN not in caplog.text
    assert SLACK_TOKEN not in caplog.text
    assert GITHUB_TOKEN not in repr(candidates)


def test_turned_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    assert LivenessChecker.from_settings() is None
    monkeypatch.setattr(settings, "secret_validation_enabled", True)
    monkeypatch.setattr(settings, "secret_validation_max_checks", 7)
    checker = LivenessChecker.from_settings()
    assert checker is not None and checker.max_checks == 7


@pytest.mark.parametrize("kwargs", [{"timeout_seconds": 0}, {"max_checks": 0}])
def test_rejects_invalid_limits(kwargs) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError):
        LivenessChecker(**kwargs)


# --- GitScanner integration -----------------------------------------------------------


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    return repo


def detections() -> list[dict]:
    return [
        {
            "RuleID": "github-pat",
            "File": "src/settings.py",
            "StartLine": 3,
            "Secret": GITHUB_TOKEN,
            "Match": f"TOKEN = '{GITHUB_TOKEN}'",
        },
        {
            "RuleID": "generic-api-key",
            "File": "tests/fixtures/config.py",
            "StartLine": 1,
            "Secret": "sample-key-123",
            "Match": "api_key = 'sample-key-123'",
        },
    ]


def scan(repository: Path, scanner: GitScanner, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(GitScanner, "_run_gitleaks", lambda self, repo, history: detections())
    return scanner.scan(
        ScanInput(target_id="demo", content="", extra={"repository_path": str(repository)})
    )


def test_git_scanner_without_a_checker_does_not_check(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = scan(repository, GitScanner(gitleaks_path="gitleaks"), monkeypatch)
    assert [r.liveness for r in results] == [None, None]


def test_git_scanner_records_liveness_and_trusts_active_tokens(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    providers = FakeProviders({"api.github.com": httpx.Response(200)})
    scanner = GitScanner(gitleaks_path="gitleaks", liveness_checker=providers.checker())
    unchecked = scan(repository, GitScanner(gitleaks_path="gitleaks"), monkeypatch)
    results = scan(repository, scanner, monkeypatch)

    assert [r.liveness for r in results] == [Liveness.ACTIVE, None]
    assert results[0].confidence == 1.0
    assert results[1].confidence == unchecked[1].confidence
    assert GITHUB_TOKEN not in results[0].model_dump_json()
