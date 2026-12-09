"""Owner/name of repositories hosted on Git platforms, from their URLs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

_SCP_LIKE = re.compile(r"^(?:[A-Za-z0-9._-]+@)?(?P<host>[A-Za-z0-9.-]+):(?P<path>.+)$")
_SEGMENT = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class RepositoryRef:
    """A hosted repository: ``host`` and ``path`` ("owner/name"; GitLab may nest groups).

    Both are lowercase, without ``.git`` or slashes around the path, so two URLs of the
    same repository (HTTPS, SSH, with or without ``.git``) compare equal.
    """

    host: str
    path: str

    @property
    def segments(self) -> list[str]:
        return self.path.split("/")


def parse_repository(url: str) -> RepositoryRef | None:
    """The repository a remote URL points to, or None for local or unparseable URLs."""
    if "://" in url:
        parts = urlsplit(url)
        if parts.scheme.lower() == "file":
            return None
        host, path = (parts.hostname or "").lower(), parts.path
    else:
        match = _SCP_LIKE.fullmatch(url)
        if match is None:
            return None
        host, path = match.group("host").lower(), match.group("path")
    path = path.strip("/")
    if path.lower().endswith(".git"):
        path = path[: -len(".git")]
    segments = path.split("/")
    if not host or len(segments) < 2 or not all(_SEGMENT.fullmatch(item) for item in segments):
        return None
    return RepositoryRef(host=host, path=path.lower())
