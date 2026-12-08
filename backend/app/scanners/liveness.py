"""Check whether a detected credential still works (#156).

A detection says a value looks like a token, not that the token is live. For tokens whose
provider offers a read-only "who am I" endpoint, this module asks that provider whether
the token is accepted:

- GitHub tokens: ``GET https://api.github.com/user``
- GitLab personal access tokens: ``GET https://gitlab.com/api/v4/user``
- Slack tokens: ``POST https://slack.com/api/auth.test``

Checking a token means sending it to the provider that issued it, so this is off unless
``SECRET_VALIDATION_ENABLED`` is set. Only these fixed hosts are contacted, redirects are not
followed, and each scan makes a bounded number of checks, each with a short timeout. The
value is only held in memory while it is checked: it is never stored, logged or returned.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass

import httpx

from backend.app.config import settings
from backend.app.scanners.models import Liveness

logger = logging.getLogger(__name__)

MAX_PARALLEL_CHECKS = 4
USER_AGENT = "Sentinel-secret-validation"

# Slack auth.test errors that mean the token itself is not usable.
_SLACK_INACTIVE_ERRORS = frozenset(
    {
        "invalid_auth",
        "not_authed",
        "account_inactive",
        "token_revoked",
        "token_expired",
        "no_permission",
        "org_login_required",
        "ekm_access_denied",
    }
)


def _rate_limited(response: httpx.Response) -> bool:
    return response.status_code == 429 or response.headers.get("x-ratelimit-remaining") == "0"


def _github(client: httpx.Client, token: str) -> Liveness:
    response = client.get(
        "https://api.github.com/user",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    if response.status_code == 200:
        return Liveness.ACTIVE
    if response.status_code == 401:
        return Liveness.INACTIVE
    if response.status_code == 403 and not _rate_limited(response):
        # Authenticated, but the token may not read the profile (an app installation token).
        return Liveness.ACTIVE
    return Liveness.UNKNOWN


def _gitlab(client: httpx.Client, token: str) -> Liveness:
    response = client.get("https://gitlab.com/api/v4/user", headers={"PRIVATE-TOKEN": token})
    if response.status_code == 200:
        return Liveness.ACTIVE
    if response.status_code == 401:
        return Liveness.INACTIVE
    if response.status_code == 403 and not _rate_limited(response):
        # A valid token without the read_user or api scope.
        return Liveness.ACTIVE
    return Liveness.UNKNOWN


def _slack(client: httpx.Client, token: str) -> Liveness:
    response = client.post(
        "https://slack.com/api/auth.test", headers={"Authorization": f"Bearer {token}"}
    )
    if response.status_code != 200:
        return Liveness.UNKNOWN
    try:
        body = response.json()
    except ValueError:
        return Liveness.UNKNOWN
    if not isinstance(body, dict):
        return Liveness.UNKNOWN
    if body.get("ok") is True:
        return Liveness.ACTIVE
    if body.get("error") in _SLACK_INACTIVE_ERRORS:
        return Liveness.INACTIVE
    return Liveness.UNKNOWN


Validator = Callable[[httpx.Client, str], Liveness]

# Gitleaks rule ids whose value is a token the provider's identity endpoint accepts.
VALIDATORS: dict[str, Validator] = {
    "github-pat": _github,
    "github-fine-grained-pat": _github,
    "github-oauth": _github,
    "github-app-token": _github,
    "gitlab-pat": _gitlab,
    "slack-bot-token": _slack,
    "slack-user-token": _slack,
    "slack-legacy-bot-token": _slack,
    "slack-legacy-token": _slack,
    "slack-legacy-workspace-token": _slack,
}


def supports(rule_id: str) -> bool:
    return rule_id in VALIDATORS


@dataclass(frozen=True)
class Candidate:
    """A detection to check. ``secret`` is held in memory only."""

    rule_id: str
    secret: str | None

    def __repr__(self) -> str:  # never show the value, even in a traceback
        return f"Candidate(rule_id={self.rule_id!r})"


class LivenessChecker:
    """Checks detected credentials with their providers. One instance serves many scans."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 5.0,
        max_checks: int = 50,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_checks < 1:
            raise ValueError("max_checks must be at least 1")
        self.timeout_seconds = timeout_seconds
        self.max_checks = max_checks
        self._transport = transport

    @classmethod
    def from_settings(cls) -> LivenessChecker | None:
        """The configured checker, or None when secret validation is turned off."""
        if not settings.secret_validation_enabled:
            return None
        return cls(
            timeout_seconds=settings.secret_validation_timeout_seconds,
            max_checks=settings.secret_validation_max_checks,
        )

    @contextmanager
    def _client(self) -> Iterator[httpx.Client]:
        with httpx.Client(
            timeout=self.timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT},
            transport=self._transport,
        ) as client:
            yield client

    def check_all(self, candidates: Sequence[Candidate]) -> list[Liveness | None]:
        """Liveness per candidate, in order; None for those not checked.

        A candidate is not checked when its rule has no validator, it has no value, or the
        scan has already used ``max_checks`` checks. The same value is checked only once.
        """
        keys: list[str | None] = []
        unique: dict[str, Candidate] = {}
        for candidate in candidates:
            if not candidate.secret or not supports(candidate.rule_id):
                keys.append(None)
                continue
            key = hashlib.sha256(
                f"{candidate.rule_id}\0{candidate.secret}".encode("utf-8", "replace")
            ).hexdigest()
            if key not in unique and len(unique) >= self.max_checks:
                keys.append(None)
                continue
            unique.setdefault(key, candidate)
            keys.append(key)

        if not unique:
            return [None] * len(candidates)

        with self._client() as client:

            def run(candidate: Candidate) -> Liveness:
                try:
                    return VALIDATORS[candidate.rule_id](client, candidate.secret or "")
                except httpx.HTTPError as exc:
                    # The exception type only: messages can include the request.
                    logger.warning(
                        "Secret validation for %s failed (%s)",
                        candidate.rule_id,
                        type(exc).__name__,
                    )
                    return Liveness.UNKNOWN

            with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CHECKS) as pool:
                results = dict(zip(unique, pool.map(run, unique.values()), strict=True))

        skipped = sum(
            1
            for key, c in zip(keys, candidates, strict=True)
            if key is None and c.secret and supports(c.rule_id)
        )
        counts = {status.value: list(results.values()).count(status) for status in Liveness}
        logger.info(
            "Checked %d credential(s): %d active, %d inactive, %d unknown; %d over the limit",
            len(results),
            counts["active"],
            counts["inactive"],
            counts["unknown"],
            skipped,
        )
        return [results[key] if key is not None else None for key in keys]
