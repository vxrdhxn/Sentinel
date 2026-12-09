"""Reading and verifying GitHub, GitLab and Bitbucket webhook events."""

import hashlib
import hmac
import json

import pytest

from backend.app.integrations.events import (
    IgnoredEvent,
    InvalidEventError,
    InvalidSignatureError,
    Platform,
    PushEvent,
    parse_bitbucket,
    parse_github,
    parse_gitlab,
    verify_hmac_sha256,
    verify_token,
)

SHA = "a" * 40
OTHER_SHA = "b" * 40


def body(payload: dict) -> bytes:
    return json.dumps(payload).encode()


def sign(secret: str, data: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()


# Signatures


def test_a_correct_hmac_signature_passes() -> None:
    data = b'{"x": 1}'
    verify_hmac_sha256("s3cret", data, sign("s3cret", data))


@pytest.mark.parametrize(
    "header",
    [None, "", "sha1=abc", sign("wrong", b'{"x": 1}'), sign("s3cret", b'{"x": 2}')],
)
def test_a_missing_or_wrong_hmac_signature_is_refused(header: str | None) -> None:
    with pytest.raises(InvalidSignatureError):
        verify_hmac_sha256("s3cret", b'{"x": 1}', header)


def test_gitlab_token_must_match() -> None:
    verify_token("s3cret", "s3cret")
    for header in (None, "", "s3cre", "s3cret2"):
        with pytest.raises(InvalidSignatureError):
            verify_token("s3cret", header)


# GitHub


def github_push(**overrides: object) -> dict:
    payload = {
        "ref": "refs/heads/feature/login",
        "after": SHA,
        "deleted": False,
        "repository": {"clone_url": "https://github.com/Acme/App.git"},
    }
    payload.update(overrides)
    return payload


def github_pr(action: str = "opened", fork: bool = False) -> dict:
    return {
        "action": action,
        "repository": {"clone_url": "https://github.com/acme/app.git"},
        "pull_request": {
            "number": 7,
            "head": {
                "ref": "fix",
                "sha": OTHER_SHA,
                "repo": {"full_name": "someone/app" if fork else "acme/app"},
            },
            "base": {"ref": "main", "sha": SHA, "repo": {"full_name": "acme/app"}},
        },
    }


def test_github_push() -> None:
    event = parse_github("push", body(github_push()))

    assert isinstance(event, PushEvent)
    assert event.platform is Platform.GITHUB
    assert event.repository.path == "acme/app"
    assert (event.branch, event.commit, event.pull_request) == ("feature/login", SHA, None)
    assert event.status_path == "acme/app"


def test_github_pull_request() -> None:
    event = parse_github("pull_request", body(github_pr()))

    assert isinstance(event, PushEvent)
    assert (event.branch, event.commit, event.pull_request) == ("fix", OTHER_SHA, 7)


@pytest.mark.parametrize(
    ("event", "payload", "reason"),
    [
        ("ping", {"zen": "hi"}, "ping"),
        ("push", github_push(ref="refs/tags/v1"), "not a branch push"),
        ("push", github_push(deleted=True), "branch deleted"),
        ("pull_request", github_pr(action="closed"), "pull request closed is not scanned"),
        ("pull_request", github_pr(fork=True), "pull requests from forks are not scanned"),
        ("issues", {}, "issues events are not scanned"),
    ],
)
def test_github_events_that_are_not_scanned(event: str, payload: dict, reason: str) -> None:
    assert parse_github(event, body(payload)) == IgnoredEvent(reason)


@pytest.mark.parametrize(
    "payload",
    [
        github_push(after="not-a-sha"),
        github_push(repository={"clone_url": "https://evil.example.com/acme/app.git"}),
        github_push(repository={}),
    ],
)
def test_github_payloads_that_do_not_make_sense_are_invalid(payload: dict) -> None:
    with pytest.raises(InvalidEventError):
        parse_github("push", body(payload))


def test_a_body_that_is_not_json_is_invalid() -> None:
    with pytest.raises(InvalidEventError):
        parse_github("push", b"not json")


# GitLab


def gitlab_project() -> dict:
    return {"id": 42, "git_http_url": "https://gitlab.com/acme/platform/api.git"}


def test_gitlab_push() -> None:
    payload = {"ref": "refs/heads/main", "checkout_sha": SHA, "project": gitlab_project()}

    event = parse_gitlab("Push Hook", body(payload))

    assert isinstance(event, PushEvent)
    assert event.repository.path == "acme/platform/api"
    assert (event.branch, event.commit) == ("main", SHA)
    assert event.status_path == "42"


def test_gitlab_push_without_a_project_id_uses_the_encoded_path() -> None:
    project = {"git_http_url": "https://gitlab.com/acme/platform/api.git"}
    payload = {"ref": "refs/heads/main", "checkout_sha": SHA, "project": project}

    event = parse_gitlab("Push Hook", body(payload))

    assert isinstance(event, PushEvent)
    assert event.status_path == "acme%2Fplatform%2Fapi"


def test_gitlab_merge_request() -> None:
    payload = {
        "project": gitlab_project(),
        "object_attributes": {
            "action": "open",
            "iid": 3,
            "source_branch": "fix",
            "source_project_id": 42,
            "target_project_id": 42,
            "last_commit": {"id": OTHER_SHA},
        },
    }

    event = parse_gitlab("Merge Request Hook", body(payload))

    assert isinstance(event, PushEvent)
    assert (event.branch, event.commit, event.pull_request) == ("fix", OTHER_SHA, 3)


@pytest.mark.parametrize(
    ("event", "payload", "reason"),
    [
        (
            "Push Hook",
            {"ref": "refs/heads/old", "checkout_sha": None, "project": gitlab_project()},
            "branch deleted",
        ),
        (
            "Merge Request Hook",
            {"object_attributes": {"action": "merge"}},
            "merge request action is not scanned",
        ),
        (
            "Merge Request Hook",
            {
                "object_attributes": {
                    "action": "open",
                    "source_project_id": 9,
                    "target_project_id": 42,
                }
            },
            "merge requests from forks are not scanned",
        ),
        ("Note Hook", {}, "Note Hook events are not scanned"),
    ],
)
def test_gitlab_events_that_are_not_scanned(event: str, payload: dict, reason: str) -> None:
    assert parse_gitlab(event, body(payload)) == IgnoredEvent(reason)


# Bitbucket


def bitbucket_repo() -> dict:
    return {"full_name": "acme/app"}


def test_bitbucket_push_uses_the_last_branch_change() -> None:
    payload = {
        "repository": bitbucket_repo(),
        "push": {
            "changes": [
                {"new": {"type": "tag", "name": "v1", "target": {"hash": SHA}}},
                {"new": {"type": "branch", "name": "main", "target": {"hash": OTHER_SHA}}},
            ]
        },
    }

    event = parse_bitbucket("repo:push", body(payload))

    assert isinstance(event, PushEvent)
    assert (event.repository.path, event.branch, event.commit) == ("acme/app", "main", OTHER_SHA)


def test_bitbucket_pull_request() -> None:
    side = {"repository": {"full_name": "acme/app"}}
    payload = {
        "repository": bitbucket_repo(),
        "pullrequest": {
            "id": 12,
            "source": {**side, "branch": {"name": "fix"}, "commit": {"hash": "abcdef123456"}},
            "destination": {**side, "branch": {"name": "main"}},
        },
    }

    event = parse_bitbucket("pullrequest:updated", body(payload))

    assert isinstance(event, PushEvent)
    assert (event.branch, event.commit, event.pull_request) == ("fix", "abcdef123456", 12)


def test_bitbucket_branch_deletion_is_ignored() -> None:
    payload = {"repository": bitbucket_repo(), "push": {"changes": [{"new": None}]}}

    assert parse_bitbucket("repo:push", body(payload)) == IgnoredEvent("no branch was updated")
