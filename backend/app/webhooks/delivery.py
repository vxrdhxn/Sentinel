"""Sending webhook requests safely (#150).

A webhook URL is chosen by an admin, but the request is made from the Sentinel server, so
it must not become a way to reach internal services (SSRF):

- Only ``https`` URLs, unless private hosts are explicitly allowed (local development).
- The host is resolved right before sending, and every address must be public unless
  private hosts are allowed.
- The request is sent to the checked address itself, with the original host in the
  ``Host`` header and TLS server name, so DNS cannot change between the check and the
  connection. Certificates are still verified against the host name.
- Redirects are not followed, the timeout is short, and the response body is not read.

Each request is signed: ``X-Sentinel-Signature: sha256=<hex>`` is an HMAC-SHA256, keyed
with the webhook's secret, of ``<timestamp>.<body>``, where the timestamp is the
``X-Sentinel-Timestamp`` header (Unix seconds). Receivers should check both.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import logging
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import httpx

logger = logging.getLogger(__name__)

Resolver = Callable[..., list[tuple[Any, ...]]]

USER_AGENT = "Sentinel-Webhooks/1"
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa")
MAX_ERROR_LENGTH = 300


class UnsafeWebhookURLError(ValueError):
    """The URL may not receive webhooks. The message is safe to show to admins."""


@dataclass(frozen=True)
class WebhookTarget:
    scheme: str
    host: str
    port: int
    path: str
    """Path and query, as given."""


@dataclass(frozen=True)
class DeliveryResult:
    delivery_id: str
    status_code: int | None
    error: str | None

    @property
    def ok(self) -> bool:
        return self.status_code is not None and 200 <= self.status_code < 300


def _ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def check_webhook_url(url: str, *, allow_private_hosts: bool) -> WebhookTarget:
    """Static checks, without network access. Raises ``UnsafeWebhookURLError``."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        raise UnsafeWebhookURLError("webhook URL is not a valid URL") from None

    allowed_schemes = {"https", "http"} if allow_private_hosts else {"https"}
    if parts.scheme not in allowed_schemes:
        raise UnsafeWebhookURLError("webhook URL must use https")
    host = (parts.hostname or "").lower()
    if not host:
        raise UnsafeWebhookURLError("webhook URL must include a host")
    if parts.username is not None or parts.password is not None:
        raise UnsafeWebhookURLError("webhook URL must not contain credentials")
    if parts.fragment:
        raise UnsafeWebhookURLError("webhook URL must not contain a fragment")

    if not allow_private_hosts:
        address = _ip(host)
        if address is not None and not address.is_global:
            raise UnsafeWebhookURLError(
                "webhook host must not be a local or private network address"
            )
        if address is None and (
            host == "localhost" or host.endswith(_LOCAL_SUFFIXES) or "." not in host
        ):
            raise UnsafeWebhookURLError(
                "webhook host must be a public host name, not a local network name"
            )

    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return WebhookTarget(
        scheme=parts.scheme,
        host=host,
        port=port or (443 if parts.scheme == "https" else 80),
        path=path,
    )


def sign(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    return f"sha256={digest.hexdigest()}"


class WebhookSender:
    def __init__(
        self,
        *,
        allow_private_hosts: bool = False,
        timeout_seconds: float = 5.0,
        resolver: Resolver = socket.getaddrinfo,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.allow_private_hosts = allow_private_hosts
        self._timeout = timeout_seconds
        self._resolver = resolver
        self._transport = transport
        self._clock = clock

    def _resolve(self, target: WebhookTarget) -> str:
        if _ip(target.host) is not None:
            return target.host
        try:
            infos = self._resolver(target.host, target.port, type=socket.SOCK_STREAM)
        except OSError:
            raise UnsafeWebhookURLError("webhook host could not be resolved") from None
        addresses = sorted({info[4][0] for info in infos})
        if not addresses:
            raise UnsafeWebhookURLError("webhook host could not be resolved")
        if not self.allow_private_hosts and any(
            not ipaddress.ip_address(address).is_global for address in addresses
        ):
            raise UnsafeWebhookURLError(
                "webhook host resolves to a local or private network address"
            )
        return addresses[0]

    def send(self, url: str, secret: str, event: str, payload: dict[str, Any]) -> DeliveryResult:
        """Deliver one event. Never raises: problems are returned as ``error``."""
        delivery_id = str(uuid4())
        try:
            target = check_webhook_url(url, allow_private_hosts=self.allow_private_hosts)
            address = self._resolve(target)
        except UnsafeWebhookURLError as exc:
            return DeliveryResult(delivery_id, None, str(exc))

        body = json.dumps(
            {"event": event, "delivery_id": delivery_id, **payload},
            separators=(",", ":"),
            default=str,
        ).encode()
        timestamp = str(int(self._clock()))
        default_port = 443 if target.scheme == "https" else 80
        host_header = target.host if target.port == default_port else f"{target.host}:{target.port}"
        netloc_host = f"[{address}]" if ":" in address else address
        pinned_url = urlunsplit(
            (target.scheme, f"{netloc_host}:{target.port}", target.path, "", "")
        )
        headers = {
            "Host": host_header,
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "X-Sentinel-Event": event,
            "X-Sentinel-Delivery": delivery_id,
            "X-Sentinel-Timestamp": timestamp,
            "X-Sentinel-Signature": sign(secret, timestamp, body),
        }
        extensions = {"sni_hostname": target.host} if target.scheme == "https" else {}

        try:
            with httpx.Client(
                transport=self._transport,
                timeout=self._timeout,
                follow_redirects=False,
                trust_env=False,  # never route through a proxy from the environment
            ) as client:
                request = client.build_request(
                    "POST", pinned_url, content=body, headers=headers, extensions=extensions
                )
                response = client.send(request, stream=True)
                response.close()  # the body is never read
        except httpx.TimeoutException:
            return DeliveryResult(delivery_id, None, "the webhook did not respond in time")
        except httpx.HTTPError as exc:
            logger.info("Webhook delivery %s failed (%s)", delivery_id, type(exc).__name__)
            return DeliveryResult(delivery_id, None, "could not connect to the webhook")

        if not 200 <= response.status_code < 300:
            return DeliveryResult(
                delivery_id,
                response.status_code,
                f"the webhook responded with HTTP {response.status_code}",
            )
        return DeliveryResult(delivery_id, response.status_code, None)
