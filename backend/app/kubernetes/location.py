"""Where a Kubernetes target points: a context of the server's kubeconfig, and namespaces.

A cluster target's URL is ``kubernetes://<context>``, optionally with
``?namespaces=payments,web`` to scan only those namespaces (default: every namespace
the credentials can list). ``<context>`` is a context name from the kubeconfig the
server reads (``KUBECONFIG``), percent-encoded if it contains ``/`` or ``:`` (EKS
contexts are ARNs), or ``in-cluster`` for the service account Sentinel runs as.

Credentials never appear in the URL or the database: they stay in the kubeconfig.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, unquote

SCHEME = "kubernetes"
IN_CLUSTER = "in-cluster"

# DNS-1123 label: what Kubernetes allows as a namespace name.
_NAMESPACE = re.compile(r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$")
_CONTEXT_MAX = 253
MAX_NAMESPACES = 100


@dataclass(frozen=True)
class ClusterLocation:
    context: str
    namespaces: tuple[str, ...] = ()
    """Namespaces to scan; empty means every namespace."""

    @property
    def in_cluster(self) -> bool:
        return self.context == IN_CLUSTER

    def to_url(self) -> str:
        url = f"{SCHEME}://{quote(self.context, safe='')}"
        if self.namespaces:
            url += "?namespaces=" + ",".join(self.namespaces)
        return url


def is_cluster_url(value: str) -> bool:
    return value.lower().startswith(f"{SCHEME}://")


def parse_cluster_url(value: str) -> ClusterLocation:
    """Parse ``kubernetes://<context>[?namespaces=a,b]``; ``ValueError`` if invalid."""
    if not is_cluster_url(value):
        raise ValueError("a Kubernetes target URL must start with kubernetes://")
    raw = value[len(SCHEME) + 3 :]
    context_part, _, query = raw.partition("?")
    if "#" in raw or "/" in context_part:
        raise ValueError("percent-encode '/' in the context name, as %2F")
    context = unquote(context_part)
    if not context or len(context) > _CONTEXT_MAX:
        raise ValueError("the Kubernetes context name must be 1-253 characters")
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in context):
        raise ValueError(
            "the Kubernetes context name must not contain spaces or control characters"
        )
    namespaces: tuple[str, ...] = ()
    if query:
        params = parse_qs(query, keep_blank_values=True)
        if set(params) != {"namespaces"} or len(params["namespaces"]) != 1:
            raise ValueError("the only query parameter allowed is namespaces=a,b")
        names = [item.strip() for item in params["namespaces"][0].split(",") if item.strip()]
        if not names:
            raise ValueError("namespaces must list at least one namespace")
        if len(names) > MAX_NAMESPACES:
            raise ValueError(f"at most {MAX_NAMESPACES} namespaces")
        for name in names:
            if not _NAMESPACE.fullmatch(name):
                raise ValueError(f"invalid namespace name: {name[:63]!r}")
        namespaces = tuple(dict.fromkeys(names))
    return ClusterLocation(context=context, namespaces=namespaces)
