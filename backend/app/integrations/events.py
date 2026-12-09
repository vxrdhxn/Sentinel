"""Git platform events: verifying and reading GitHub, GitLab and Bitbucket webhooks.

Each platform calls Sentinel when code is pushed or a pull request (merge request) is
opened or updated. This module checks that a call really comes from the platform, using
the secret shared when the webhook was set up, and reads from it what to scan: the
repository, the branch and the commit. It never reads file contents.

Pull requests from forks are ignored: their branch is not in the registered repository,
so Sentinel could not clone it with the target's URL.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import quote

from backend.app.targets.urls import RepositoryRef, parse_repository


class Platform(StrEnum):
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"


PLATFORM_NAMES = {
    Platform.GITHUB: "GitHub",
    Platform.GITLAB: "GitLab",
    Platform.BITBUCKET: "Bitbucket",
}

# Cloud hosts only: statuses are reported to these fixed API hosts.
PLATFORM_HOSTS = {
    Platform.GITHUB: "github.com",
    Platform.GITLAB: "gitlab.com",
    Platform.BITBUCKET: "bitbucket.org",
}

_SHA = frozenset("0123456789abcdef")


class InvalidSignatureError(Exception):
    """The request is not signed with the configured secret."""


class InvalidEventError(ValueError):
    """The payload is not what the platform sends for this event."""


@dataclass(frozen=True)
class PushEvent:
    """Code to scan: ``commit`` on ``branch`` of ``repository``."""

    platform: Platform
    repository: RepositoryRef
    branch: str
    commit: str
    pull_request: int | None = None
    project_id: int | None = None
    """GitLab's numeric project id, used to report statuses."""

    @property
    def status_path(self) -> str:
        """The repository as the platform's status API addresses it."""
        if self.platform is Platform.GITLAB:
            return str(self.project_id) if self.project_id else quote(self.repository.path, safe="")
        return self.repository.path


@dataclass(frozen=True)
class IgnoredEvent:
    """A valid event Sentinel does not act on, and why."""

    reason: str


def verify_hmac_sha256(secret: str, body: bytes, header: str | None) -> None:
    """Check a ``sha256=<hex>`` signature header (GitHub, Bitbucket)."""
    if not header or not header.startswith("sha256="):
        raise InvalidSignatureError()
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, header.removeprefix("sha256=").strip().lower()):
        raise InvalidSignatureError()


def verify_token(secret: str, header: str | None) -> None:
    """Check GitLab's ``X-Gitlab-Token``, which carries the secret itself."""
    if not header or not hmac.compare_digest(secret.encode("utf-8"), header.encode("utf-8")):
        raise InvalidSignatureError()


def _load(body: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise InvalidEventError("body is not JSON") from None
    if not isinstance(payload, dict):
        raise InvalidEventError("body is not a JSON object")
    return payload


def _get(data: Any, *keys: str) -> Any:
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _text(data: Any, *keys: str) -> str:
    value = _get(data, *keys)
    if not isinstance(value, str) or not value:
        raise InvalidEventError(f"missing {'.'.join(keys)}")
    return value


def _commit(value: str) -> str:
    value = value.lower()
    if not 7 <= len(value) <= 64 or not set(value) <= _SHA:
        raise InvalidEventError("invalid commit")
    return value


def _repository(platform: Platform, url: str) -> RepositoryRef:
    repository = parse_repository(url)
    if repository is None or repository.host != PLATFORM_HOSTS[platform]:
        raise InvalidEventError("unexpected repository URL")
    return repository


# GitHub: https://docs.github.com/webhooks/webhook-events-and-payloads

GITHUB_PR_ACTIONS = frozenset({"opened", "synchronize", "reopened", "ready_for_review"})


def parse_github(event: str | None, body: bytes) -> PushEvent | IgnoredEvent:
    payload = _load(body)
    if event == "ping":
        return IgnoredEvent("ping")
    if event == "push":
        ref = _text(payload, "ref")
        if not ref.startswith("refs/heads/"):
            return IgnoredEvent("not a branch push")
        if payload.get("deleted") is True:
            return IgnoredEvent("branch deleted")
        return PushEvent(
            platform=Platform.GITHUB,
            repository=_repository(Platform.GITHUB, _text(payload, "repository", "clone_url")),
            branch=ref.removeprefix("refs/heads/"),
            commit=_commit(_text(payload, "after")),
        )
    if event == "pull_request":
        if payload.get("action") not in GITHUB_PR_ACTIONS:
            return IgnoredEvent(f"pull request {payload.get('action')!s:.40} is not scanned")
        head, base = _get(payload, "pull_request", "head"), _get(payload, "pull_request", "base")
        if _get(head, "repo", "full_name") != _get(base, "repo", "full_name"):
            return IgnoredEvent("pull requests from forks are not scanned")
        number = _get(payload, "pull_request", "number")
        return PushEvent(
            platform=Platform.GITHUB,
            repository=_repository(Platform.GITHUB, _text(payload, "repository", "clone_url")),
            branch=_text(head, "ref"),
            commit=_commit(_text(head, "sha")),
            pull_request=number if isinstance(number, int) else None,
        )
    return IgnoredEvent(f"{event or 'unknown'!s:.40} events are not scanned")


# GitLab: https://docs.gitlab.com/user/project/integrations/webhook_events/

GITLAB_MR_ACTIONS = frozenset({"open", "reopen", "update"})


def _project_id(value: Any) -> int | None:
    return value if isinstance(value, int) and value > 0 else None


def parse_gitlab(event: str | None, body: bytes) -> PushEvent | IgnoredEvent:
    payload = _load(body)
    if event == "Push Hook":
        ref = _text(payload, "ref")
        if not ref.startswith("refs/heads/"):
            return IgnoredEvent("not a branch push")
        checkout = payload.get("checkout_sha")
        if not isinstance(checkout, str) or not checkout:
            return IgnoredEvent("branch deleted")
        return PushEvent(
            platform=Platform.GITLAB,
            repository=_repository(Platform.GITLAB, _text(payload, "project", "git_http_url")),
            branch=ref.removeprefix("refs/heads/"),
            commit=_commit(checkout),
            project_id=_project_id(_get(payload, "project", "id")),
        )
    if event == "Merge Request Hook":
        attributes = payload.get("object_attributes")
        if _get(attributes, "action") not in GITLAB_MR_ACTIONS:
            return IgnoredEvent("merge request action is not scanned")
        if _get(attributes, "source_project_id") != _get(attributes, "target_project_id"):
            return IgnoredEvent("merge requests from forks are not scanned")
        iid = _get(attributes, "iid")
        return PushEvent(
            platform=Platform.GITLAB,
            repository=_repository(Platform.GITLAB, _text(payload, "project", "git_http_url")),
            branch=_text(attributes, "source_branch"),
            commit=_commit(_text(attributes, "last_commit", "id")),
            pull_request=iid if isinstance(iid, int) else None,
            project_id=_project_id(_get(payload, "project", "id")),
        )
    return IgnoredEvent(f"{event or 'unknown'!s:.40} events are not scanned")


# Bitbucket Cloud: https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/

BITBUCKET_PR_EVENTS = frozenset({"pullrequest:created", "pullrequest:updated"})


def _bitbucket_repository(data: Any) -> RepositoryRef:
    full_name = _text(data, "full_name")
    return _repository(Platform.BITBUCKET, f"https://bitbucket.org/{full_name}")


def parse_bitbucket(event: str | None, body: bytes) -> PushEvent | IgnoredEvent:
    payload = _load(body)
    if event == "repo:push":
        changes = _get(payload, "push", "changes")
        branches = [
            change["new"]
            for change in (changes if isinstance(changes, list) else [])
            if isinstance(change, dict) and _get(change, "new", "type") == "branch"
        ]
        if not branches:
            return IgnoredEvent("no branch was updated")
        latest = branches[-1]
        return PushEvent(
            platform=Platform.BITBUCKET,
            repository=_bitbucket_repository(payload.get("repository")),
            branch=_text(latest, "name"),
            commit=_commit(_text(latest, "target", "hash")),
        )
    if event in BITBUCKET_PR_EVENTS:
        source = _get(payload, "pullrequest", "source")
        destination = _get(payload, "pullrequest", "destination")
        if _get(source, "repository", "full_name") != _get(destination, "repository", "full_name"):
            return IgnoredEvent("pull requests from forks are not scanned")
        number = _get(payload, "pullrequest", "id")
        return PushEvent(
            platform=Platform.BITBUCKET,
            repository=_bitbucket_repository(payload.get("repository")),
            branch=_text(source, "branch", "name"),
            commit=_commit(_text(source, "commit", "hash")),
            pull_request=number if isinstance(number, int) else None,
        )
    return IgnoredEvent(f"{event or 'unknown'!s:.40} events are not scanned")
