"""Webhook delivery (#150): URL safety, address pinning, signing. No network access."""

import hashlib
import hmac
import json
import socket

import httpx
import pytest

from backend.app.webhooks.delivery import (
    UnsafeWebhookURLError,
    WebhookSender,
    check_webhook_url,
    sign,
)

SECRET = "whsec_test"
PUBLIC_IP = "93.184.216.34"


def resolver_for(*addresses: str):  # type: ignore[no-untyped-def]
    def resolve(host, port, type=socket.SOCK_STREAM):  # type: ignore[no-untyped-def]  # noqa: A002
        family = socket.AF_INET6 if ":" in addresses[0] else socket.AF_INET
        return [(family, type, 6, "", (address, port)) for address in addresses]

    return resolve


def failing_resolver(host, port, type=socket.SOCK_STREAM):  # type: ignore[no-untyped-def]  # noqa: A002
    raise socket.gaierror("no such host")


class Recorder:
    def __init__(self, response: httpx.Response | Exception) -> None:
        self.response = response
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def sender(recorder: Recorder, *addresses: str, **options) -> WebhookSender:  # type: ignore[no-untyped-def]
    return WebhookSender(
        resolver=resolver_for(*(addresses or (PUBLIC_IP,))),
        transport=httpx.MockTransport(recorder),
        clock=lambda: 1_765_000_000,
        **options,
    )


# --- static URL checks ----------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://hooks.example.com/x",
        "ftp://hooks.example.com/x",
        "https://user:pass@hooks.example.com/x",
        "https://hooks.example.com/x#frag",
        "https://127.0.0.1/x",
        "https://10.0.0.5/x",
        "https://169.254.169.254/latest/meta-data",
        "https://[::1]/x",
        "https://localhost/x",
        "https://metadata.internal/x",
        "https://intranet/x",
        "https://hooks.example.com:99999/x",
        "not a url",
    ],
)
def test_unsafe_urls_are_refused(url: str) -> None:
    with pytest.raises(UnsafeWebhookURLError):
        check_webhook_url(url, allow_private_hosts=False)


def test_public_https_url_is_accepted() -> None:
    target = check_webhook_url("https://Hooks.Example.com:8443/in?x=1", allow_private_hosts=False)

    assert (target.scheme, target.host, target.port, target.path) == (
        "https",
        "hooks.example.com",
        8443,
        "/in?x=1",
    )


def test_private_hosts_and_http_can_be_allowed_for_development() -> None:
    target = check_webhook_url("http://localhost:9000/hook", allow_private_hosts=True)

    assert (target.host, target.port) == ("localhost", 9000)


# --- sending --------------------------------------------------------------------------


def test_request_is_pinned_to_the_checked_address_and_signed() -> None:
    recorder = Recorder(httpx.Response(204))

    result = sender(recorder).send(
        "https://hooks.example.com/sentinel?team=sec", SECRET, "scan.completed", {"scan": {}}
    )

    assert result.ok
    assert result.error is None
    [request] = recorder.requests
    assert request.method == "POST"
    assert request.url.host == PUBLIC_IP
    assert request.url.scheme == "https"
    assert request.url.port is None  # httpx drops the default port
    assert request.url.raw_path == b"/sentinel?team=sec"
    assert request.headers["host"] == "hooks.example.com"
    assert request.extensions["sni_hostname"] == "hooks.example.com"
    assert request.headers["x-sentinel-event"] == "scan.completed"
    assert request.headers["x-sentinel-delivery"] == result.delivery_id
    assert request.headers["x-sentinel-timestamp"] == "1765000000"

    body = request.content
    expected = hmac.new(SECRET.encode(), b"1765000000." + body, hashlib.sha256).hexdigest()
    assert request.headers["x-sentinel-signature"] == f"sha256={expected}"
    assert json.loads(body) == {
        "event": "scan.completed",
        "delivery_id": result.delivery_id,
        "scan": {},
    }


def test_ipv6_address_and_custom_port() -> None:
    recorder = Recorder(httpx.Response(200))

    sender(recorder, "2606:2800:220:1:248:1893:25c8:1946").send(
        "https://hooks.example.com:8443/x", SECRET, "ping", {}
    )

    [request] = recorder.requests
    assert request.url.host == "2606:2800:220:1:248:1893:25c8:1946"
    assert request.url.port == 8443
    assert request.headers["host"] == "hooks.example.com:8443"


@pytest.mark.parametrize(
    "addresses",
    [("10.1.2.3",), ("127.0.0.1",), ("169.254.169.254",), (PUBLIC_IP, "192.168.1.10"), ("::1",)],
)
def test_host_resolving_to_a_private_address_is_not_contacted(addresses: tuple[str, ...]) -> None:
    recorder = Recorder(httpx.Response(200))

    result = sender(recorder, *addresses).send("https://hooks.example.com/x", SECRET, "ping", {})

    assert not result.ok
    assert result.error == "webhook host resolves to a local or private network address"
    assert recorder.requests == []


def test_private_addresses_can_be_allowed() -> None:
    recorder = Recorder(httpx.Response(200))

    result = sender(recorder, "10.1.2.3", allow_private_hosts=True).send(
        "http://hooks.lan/x", SECRET, "ping", {}
    )

    assert result.ok
    assert recorder.requests[0].url.host == "10.1.2.3"
    assert "sni_hostname" not in recorder.requests[0].extensions


def test_unresolvable_host() -> None:
    recorder = Recorder(httpx.Response(200))
    unresolvable = WebhookSender(resolver=failing_resolver, transport=httpx.MockTransport(recorder))

    result = unresolvable.send("https://nowhere.example.com/x", SECRET, "ping", {})

    assert result.error == "webhook host could not be resolved"
    assert recorder.requests == []


def test_redirects_are_not_followed() -> None:
    recorder = Recorder(httpx.Response(302, headers={"Location": "http://169.254.169.254/"}))

    result = sender(recorder).send("https://hooks.example.com/x", SECRET, "ping", {})

    assert len(recorder.requests) == 1
    assert result.status_code == 302
    assert result.error == "the webhook responded with HTTP 302"


def test_error_status_is_reported() -> None:
    result = sender(Recorder(httpx.Response(500, text="stack trace"))).send(
        "https://hooks.example.com/x", SECRET, "ping", {}
    )

    assert result.status_code == 500
    assert result.error == "the webhook responded with HTTP 500"


@pytest.mark.parametrize(
    ("exception", "message"),
    [
        (httpx.ReadTimeout("slow"), "the webhook did not respond in time"),
        (httpx.ConnectError("refused"), "could not connect to the webhook"),
    ],
)
def test_network_errors_are_reported_not_raised(exception: Exception, message: str) -> None:
    result = sender(Recorder(exception)).send("https://hooks.example.com/x", SECRET, "ping", {})

    assert result.status_code is None
    assert result.error == message


def test_sign_matches_the_documented_scheme() -> None:
    digest = hmac.new(b"k", b"1.{}", hashlib.sha256).hexdigest()

    assert sign("k", "1", b"{}") == f"sha256={digest}"
