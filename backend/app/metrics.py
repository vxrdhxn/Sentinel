"""Prometheus metrics (#138).

- ``sentinel_http_requests_total`` and ``sentinel_http_request_duration_seconds``: by
  method, route template and status. Route templates (``/api/v1/findings/{finding_id}``),
  never raw paths, keep the number of label values bounded; unmatched paths share one.
- ``sentinel_scans_total`` and ``sentinel_scan_duration_seconds``: by final status.
- ``sentinel_findings``: findings by severity and status, counted in the database when
  Prometheus scrapes, so the value is right however many API processes run.

``GET /metrics`` serves them. ``METRICS_ENABLED=false`` turns it off; with
``METRICS_TOKEN`` set it requires ``Authorization: Bearer <token>``.
"""

from __future__ import annotations

import hmac
import logging
import time
from collections.abc import Callable, Iterator

from fastapi import APIRouter, HTTPException, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import Collector
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.models.finding import Finding
from backend.app.workspaces.scope import ALL_WORKSPACES

logger = logging.getLogger(__name__)

UNMATCHED_ROUTE = "<unmatched>"

registry = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS = Counter(
    "sentinel_http_requests",
    "HTTP requests handled",
    ["method", "route", "status"],
    registry=registry,
)
HTTP_DURATION = Histogram(
    "sentinel_http_request_duration_seconds",
    "Time to handle an HTTP request",
    ["method", "route"],
    registry=registry,
)
SCANS = Counter(
    "sentinel_scans",
    "Scans that reached a final status",
    ["status"],
    registry=registry,
)
SCAN_DURATION = Histogram(
    "sentinel_scan_duration_seconds",
    "Time from a scan starting to run until it finished",
    ["status"],
    buckets=(1, 5, 15, 30, 60, 120, 300, 600, 1800),
    registry=registry,
)


def record_scan(status: str, duration_seconds: float | None) -> None:
    """Count a scan that reached ``status``; the duration is known once it has run."""
    SCANS.labels(status=status).inc()
    if duration_seconds is not None:
        SCAN_DURATION.labels(status=status).observe(max(0.0, duration_seconds))


class FindingsCollector(Collector):
    """Findings by severity and status, read from the database at scrape time."""

    def __init__(self, session_factory: Callable[[], Session] = SessionLocal) -> None:
        self._session_factory = session_factory

    def collect(self) -> Iterator[GaugeMetricFamily]:
        gauge = GaugeMetricFamily(
            "sentinel_findings",
            "Findings by severity and status",
            labels=["severity", "status"],
        )
        try:
            with self._session_factory() as db:
                rows = db.execute(
                    select(Finding.severity, Finding.status, func.count())
                    .group_by(Finding.severity, Finding.status)
                    .execution_options(**ALL_WORKSPACES)
                ).all()
        except Exception as exc:  # the database being down must not break the scrape
            logger.warning("Could not count findings for metrics (%s)", type(exc).__name__)
            return
        for severity, status, count in rows:
            gauge.add_metric([str(severity), str(status)], count)
        yield gauge


registry.register(FindingsCollector())


def route_template(scope: Scope) -> str:
    """The matched route as a template, e.g. ``/api/v1/findings/{finding_id}``.

    Built from the request path with each path parameter's value put back as
    ``{name}``, which works however routers are nested. Unmatched requests share one
    label, so arbitrary paths cannot create new label values.
    """
    if scope.get("route") is None:
        return UNMATCHED_ROUTE
    names = {str(value): name for name, value in scope.get("path_params", {}).items()}
    segments = [
        f"{{{names[segment]}}}" if segment in names else segment
        for segment in scope["path"].split("/")
    ]
    return "/".join(segments)


class MetricsMiddleware:
    """Counts and times HTTP requests by route template. Pure ASGI, like the others."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status_code = 500

        async def send_with_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        finally:
            template = route_template(scope)
            method = scope["method"]
            HTTP_REQUESTS.labels(method=method, route=template, status=str(status_code)).inc()
            HTTP_DURATION.labels(method=method, route=template).observe(
                time.perf_counter() - started
            )


router = APIRouter(include_in_schema=False)


@router.get("/metrics")
def metrics(request: Request) -> Response:
    if not settings.metrics_enabled:
        raise HTTPException(status_code=404, detail="Not Found")
    token = settings.metrics_token.get_secret_value() if settings.metrics_token else None
    if token:
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            raise HTTPException(
                status_code=401,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"},
            )
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
