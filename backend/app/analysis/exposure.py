"""Exposure analysis: who can read the repository a finding is in.

Exposure is the largest single risk factor (up to 25 points): a key in a public repository
is readable by anyone on the internet, one in a private repository only by its members.
Until now the caller had to say which applied. This module works it out:

- a repository on this server's filesystem is ``local``;
- a repository on GitHub, GitLab or Bitbucket is ``public`` if the provider's API shows it
  to an anonymous caller as public, and ``internal`` if the API answers that it is private
  or does not show it at all (private repositories are hidden from anonymous callers);
- anything else, or a provider that cannot be reached, is ``internal``, the previous
  default, with a reason saying the exposure could not be determined.

Only the provider's fixed API host is contacted, without credentials, without following
redirects, and only with the repository's owner and name: never repository contents.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import quote, urlsplit

import httpx

from backend.app.config import settings
from backend.app.risk.models import ExposureLevel
from backend.app.targets.models import RepositoryTarget

logger = logging.getLogger(__name__)

USER_AGENT = "Sentinel-exposure-analysis"

_SCP_LIKE = re.compile(r"^(?:[A-Za-z0-9._-]+@)?(?P<host>[A-Za-z0-9.-]+):(?P<path>.+)$")
_SEGMENT = re.compile(r"^[A-Za-z0-9._-]+$")


class ExposureSource(StrEnum):
    """Where a scan's exposure came from."""

    REQUESTED = "requested"
    """Set by whoever started the scan."""
    DETECTED = "detected"
    """Worked out by exposure analysis."""
    DEFAULT = "default"
    """Analysis could not tell (or is off), so the default applies."""


@dataclass(frozen=True)
class ExposureAssessment:
    level: ExposureLevel
    source: ExposureSource
    reason: str
    """Why, in a sentence safe to show users. Never contains credentials."""


@dataclass(frozen=True)
class _Repository:
    host: str
    path: str  # "owner/name" (GitLab: "group/subgroup/name"), without ".git"


def _repository(url: str) -> _Repository | None:
    if "://" in url:
        parts = urlsplit(url)
        host, path = (parts.hostname or "").lower(), parts.path
    else:
        match = _SCP_LIKE.fullmatch(url)
        if match is None:
            return None
        host, path = match.group("host").lower(), match.group("path")
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[: -len(".git")]
    segments = path.split("/")
    if len(segments) < 2 or not all(_SEGMENT.fullmatch(item) for item in segments):
        return None
    return _Repository(host=host, path=path)


Fetch = Callable[[str], httpx.Response]


def _github(repository: _Repository, fetch: Fetch) -> bool | None:
    if len(repository.path.split("/")) != 2:
        return None
    response = fetch(f"https://api.github.com/repos/{repository.path}")
    if response.status_code == 404:
        return False
    if response.status_code != 200:
        return None
    return response.json().get("private") is False


def _gitlab(repository: _Repository, fetch: Fetch) -> bool | None:
    response = fetch(f"https://gitlab.com/api/v4/projects/{quote(repository.path, safe='')}")
    if response.status_code in (401, 403, 404):
        return False
    if response.status_code != 200:
        return None
    return response.json().get("visibility") == "public"


def _bitbucket(repository: _Repository, fetch: Fetch) -> bool | None:
    if len(repository.path.split("/")) != 2:
        return None
    response = fetch(f"https://api.bitbucket.org/2.0/repositories/{repository.path}")
    if response.status_code in (401, 403, 404):
        return False
    if response.status_code != 200:
        return None
    return response.json().get("is_private") is False


_PROVIDERS: dict[str, tuple[str, Callable[[_Repository, Fetch], bool | None]]] = {
    "github.com": ("GitHub", _github),
    "gitlab.com": ("GitLab", _gitlab),
    "bitbucket.org": ("Bitbucket", _bitbucket),
}


class ExposureAnalyzer:
    def __init__(
        self,
        *,
        enabled: bool | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        # None: read from settings at every call, so operators and tests can change them.
        self._enabled = enabled
        self._timeout = timeout_seconds
        self._transport = transport

    @property
    def enabled(self) -> bool:
        return settings.exposure_detection_enabled if self._enabled is None else self._enabled

    @property
    def timeout(self) -> float:
        return (
            settings.exposure_detection_timeout_seconds if self._timeout is None else self._timeout
        )

    def assess(
        self, target: RepositoryTarget, requested: ExposureLevel | None = None
    ) -> ExposureAssessment:
        """The exposure to score a scan of ``target`` with. A requested level always wins."""
        if requested is not None:
            return ExposureAssessment(
                requested, ExposureSource.REQUESTED, "Set when the scan was started."
            )
        if target.is_local:
            return ExposureAssessment(
                ExposureLevel.LOCAL,
                ExposureSource.DETECTED,
                "The repository is on the Sentinel server's filesystem.",
            )
        unknown = ExposureAssessment(
            ExposureLevel.INTERNAL,
            ExposureSource.DEFAULT,
            "Could not determine who can read the repository; assuming internal.",
        )
        if not self.enabled:
            return ExposureAssessment(
                ExposureLevel.INTERNAL,
                ExposureSource.DEFAULT,
                "Exposure detection is off; assuming internal.",
            )
        repository = _repository(target.url)
        provider = _PROVIDERS.get(repository.host) if repository is not None else None
        if repository is None or provider is None:
            return unknown
        name, check = provider
        try:
            with httpx.Client(
                timeout=self.timeout,
                follow_redirects=False,
                transport=self._transport,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            ) as client:
                public = check(repository, client.get)
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Exposure check against %s failed (%s)", name, type(exc).__name__)
            return unknown
        if public is None:
            return unknown
        if public:
            return ExposureAssessment(
                ExposureLevel.PUBLIC,
                ExposureSource.DETECTED,
                f"{name} shows the repository publicly: anyone can read it.",
            )
        return ExposureAssessment(
            ExposureLevel.INTERNAL,
            ExposureSource.DETECTED,
            f"{name} does not show the repository publicly: it is private or restricted.",
        )
