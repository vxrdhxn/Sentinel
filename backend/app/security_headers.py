"""Security headers on every API response (#102).

A pure ASGI middleware, so it adds headers without buffering responses or interfering
with background tasks (scans run as background tasks).

- ``X-Content-Type-Options: nosniff``: no MIME sniffing of JSON into something executable
- ``X-Frame-Options: DENY`` and ``Content-Security-Policy: frame-ancestors 'none'``: no
  framing (clickjacking). Only ``frame-ancestors``, so the interactive docs still load.
- ``Referrer-Policy: no-referrer``
- ``Cache-Control: no-store`` on ``/api/`` responses and on any request that carries
  credentials, so tokens and findings are not kept by browsers or shared caches. An
  endpoint that sets its own ``Cache-Control`` keeps it.
- ``Strict-Transport-Security`` on HTTPS responses (behind a TLS proxy, uvicorn sets the
  scheme from X-Forwarded-Proto when the proxy is trusted). ``HSTS_MAX_AGE_SECONDS=0``
  turns it off.
"""

from __future__ import annotations

from collections.abc import Callable

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.config import settings

STATIC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
}


class SecurityHeadersMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        hsts_max_age: Callable[[], int] = lambda: settings.hsts_max_age_seconds,
    ) -> None:
        self.app = app
        self._hsts_max_age = hsts_max_age

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        sensitive = scope["path"].startswith("/api/") or any(
            name == b"authorization" for name, _ in scope["headers"]
        )
        https = scope.get("scheme") == "https"

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in STATIC_HEADERS.items():
                    headers.setdefault(name, value)
                if sensitive and "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
                max_age = self._hsts_max_age()
                if https and max_age > 0:
                    headers.setdefault(
                        "Strict-Transport-Security", f"max-age={max_age}; includeSubDomains"
                    )
            await send(message)

        await self.app(scope, receive, send_with_headers)
