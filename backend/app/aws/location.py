"""Where an AWS target points: a profile of the server's AWS configuration.

An AWS target's URL is ``aws://<profile>``, optionally with ``?regions=us-east-1,eu-west-1``
(Secrets Manager regions; default: the profile's region) and ``&buckets=a,b`` (scan only
these S3 buckets; default: every bucket of the account). ``<profile>`` is a named profile
in the server's AWS config, or ``default`` for the standard credential chain: environment
variables, the default profile, or the role of the instance, task or pod Sentinel runs as.

Credentials never appear in the URL or the database.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, unquote

SCHEME = "aws"
DEFAULT_PROFILE = "default"
MAX_REGIONS = 40
MAX_BUCKETS = 100

_PROFILE_MAX = 128
_REGION = re.compile(r"^[a-z]{2,4}(-[a-z]{2,12}){1,2}-\d{1,2}$")
_BUCKET = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")


@dataclass(frozen=True)
class AwsLocation:
    profile: str
    regions: tuple[str, ...] = ()
    """Regions to read Secrets Manager in; empty means the profile's region."""
    buckets: tuple[str, ...] = ()
    """S3 buckets to scan; empty means every bucket."""

    def to_url(self) -> str:
        query = "&".join(
            f"{name}={','.join(values)}"
            for name, values in (("regions", self.regions), ("buckets", self.buckets))
            if values
        )
        return f"{SCHEME}://{quote(self.profile, safe='')}" + (f"?{query}" if query else "")


def is_aws_url(value: str) -> bool:
    return value.lower().startswith(f"{SCHEME}://")


def parse_aws_url(value: str) -> AwsLocation:
    """Parse ``aws://<profile>[?regions=a,b][&buckets=c,d]``; ``ValueError`` if invalid."""
    if not is_aws_url(value):
        raise ValueError("an AWS target URL must start with aws://")
    raw = value[len(SCHEME) + 3 :]
    profile_part, _, query = raw.partition("?")
    if "#" in raw or "/" in profile_part or "@" in profile_part:
        raise ValueError("percent-encode '/', '@' and '#' in the AWS profile name")
    profile = unquote(profile_part)
    if not profile or len(profile) > _PROFILE_MAX:
        raise ValueError(f"the AWS profile name must be 1-{_PROFILE_MAX} characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in profile):
        raise ValueError("the AWS profile name must not contain control characters")
    params = parse_qs(query, keep_blank_values=True) if query else {}
    if set(params) - {"regions", "buckets"} or any(len(item) != 1 for item in params.values()):
        raise ValueError("the only query parameters allowed are regions=a,b and buckets=a,b")
    return AwsLocation(
        profile=profile,
        regions=_names(params, "regions", _REGION, MAX_REGIONS),
        buckets=_names(params, "buckets", _BUCKET, MAX_BUCKETS),
    )


def _names(
    params: dict[str, list[str]], key: str, pattern: re.Pattern[str], limit: int
) -> tuple[str, ...]:
    if key not in params:
        return ()
    names = [item.strip() for item in params[key][0].split(",") if item.strip()]
    if not names:
        raise ValueError(f"{key} must list at least one name")
    if len(names) > limit:
        raise ValueError(f"at most {limit} {key}")
    for name in names:
        if not pattern.fullmatch(name):
            raise ValueError(f"invalid name in {key}: {name[:63]!r}")
    return tuple(dict.fromkeys(names))
