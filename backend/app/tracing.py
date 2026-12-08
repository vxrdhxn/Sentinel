"""Distributed tracing with OpenTelemetry (#158).

Off unless ``TRACING_ENABLED`` is set. When on, spans are exported over OTLP/HTTP to the
endpoint named by the standard ``OTEL_EXPORTER_OTLP_ENDPOINT`` (or
``OTEL_EXPORTER_OTLP_TRACES_ENDPOINT``) variable, which defaults to
``http://localhost:4318``.

What is traced:

- every API request except ``/health`` and ``/metrics`` (FastAPI instrumentation);
- every SQL statement (SQLAlchemy instrumentation): the statement text with its
  placeholders, never the bound parameters;
- the scan pipeline, through ``tracer`` spans in the scan service and orchestrator.

No secret material goes into a span:

- request headers are not captured, so neither is the ``Authorization`` header;
- query strings are removed from URLs, as they are from logs (#121);
- httpx is not auto-instrumented, because a webhook URL can itself be a credential (a
  Slack incoming webhook, for example);
- exception messages are never exported, only exception types: a scanner's error can
  quote what it scanned, and a database error can quote row values. ``span`` records
  only the type, and ``RedactingSpanExporter`` removes messages that instrumentations add.

With tracing off, ``tracer`` is OpenTelemetry's no-op tracer, so the manual spans cost
next to nothing.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import Event, ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.trace import Span, Status, StatusCode
from opentelemetry.util.types import AttributeValue
from sqlalchemy.engine import Engine

from backend.app.config import Settings

logger = logging.getLogger(__name__)

# Spans of the scan pipeline. A proxy until a provider is set, so importing modules may
# keep a reference before configure_tracing runs.
tracer = trace.get_tracer("sentinel")

# Not traced: probes and scrapes would drown out real traffic.
EXCLUDED_URLS = "/health,/metrics"


@contextmanager
def span(name: str, **attributes: AttributeValue) -> Iterator[Span]:
    """A child span of the current one. A failure is recorded by exception type only."""
    with tracer.start_as_current_span(
        name,
        attributes=attributes,
        record_exception=False,
        set_status_on_exception=False,
    ) as current:
        try:
            yield current
        except BaseException as exc:
            current.set_attribute("error.type", type(exc).__name__)
            current.set_status(Status(StatusCode.ERROR))
            raise


class RedactingSpanExporter(SpanExporter):
    """Removes exception and error messages from spans before they leave the process.

    Instrumentations put messages in span statuses and ``exception`` events, and those can
    quote data: PostgreSQL's "Key (email)=(...) already exists", or an error that repeats
    the scanned text. Spans keep their error status and the exception type.
    """

    def __init__(self, exporter: SpanExporter) -> None:
        self._exporter = exporter

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self._exporter.export([_redact(span) for span in spans])

    def shutdown(self) -> None:
        self._exporter.shutdown()

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return self._exporter.force_flush(timeout_millis)


def _redact_event(event: Event) -> Event:
    if event.name != "exception":
        return event
    kept = {k: v for k, v in (event.attributes or {}).items() if k == "exception.type"}
    return Event(event.name, attributes=kept, timestamp=event.timestamp)


# URL attributes of the HTTP semantic conventions, old and new; queries are removed.
_URL_ATTRIBUTES = frozenset({"http.url", "http.target", "url.full"})
_DROPPED_ATTRIBUTES = frozenset({"url.query"})


def _redact_attributes(attributes: Mapping[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, value in attributes.items():
        if key in _DROPPED_ATTRIBUTES:
            continue
        if key in _URL_ATTRIBUTES and isinstance(value, str):
            value = value.split("?", 1)[0]
        redacted[key] = value
    return redacted


def _redact(original: ReadableSpan) -> ReadableSpan:
    attributes = original.attributes or {}
    has_exception = any(event.name == "exception" for event in original.events)
    has_query = any(
        key in _DROPPED_ATTRIBUTES or (key in _URL_ATTRIBUTES and "?" in str(value))
        for key, value in attributes.items()
    )
    if not original.status.description and not has_exception and not has_query:
        return original
    return ReadableSpan(
        name=original.name,
        context=original.context,
        parent=original.parent,
        resource=original.resource,
        attributes=_redact_attributes(attributes),
        events=[_redact_event(event) for event in original.events],
        links=original.links,
        kind=original.kind,
        status=Status(original.status.status_code),
        start_time=original.start_time,
        end_time=original.end_time,
        instrumentation_scope=original.instrumentation_scope,
    )


def build_tracer_provider(
    settings: Settings, exporter: SpanExporter | None = None
) -> TracerProvider:
    """A provider for ``settings``; ``exporter`` replaces the OTLP exporter (tests)."""
    provider = TracerProvider(
        resource=Resource.create({SERVICE_NAME: settings.tracing_service_name}),
        sampler=ParentBased(TraceIdRatioBased(settings.tracing_sample_ratio)),
    )
    if exporter is None:
        # Imported here: only needed when spans really leave the process.
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        exporter = OTLPSpanExporter()
    provider.add_span_processor(BatchSpanProcessor(RedactingSpanExporter(exporter)))
    return provider


def configure_tracing(
    app: FastAPI,
    engine: Engine,
    settings: Settings,
    *,
    exporter: SpanExporter | None = None,
) -> TracerProvider | None:
    """Turn tracing on for ``app`` and ``engine`` when the settings ask for it.

    Returns the provider, or None when tracing is off (nothing is configured then).
    """
    if not settings.tracing_enabled:
        return None

    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

    provider = build_tracer_provider(settings, exporter)
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=provider,
        excluded_urls=EXCLUDED_URLS,
        # One span per request, without a child for every ASGI message.
        exclude_spans=["receive", "send"],
    )
    SQLAlchemyInstrumentor().instrument(
        engine=engine, tracer_provider=provider, enable_commenter=False
    )
    logger.info(
        "Tracing enabled for service %s (sample ratio %s)",
        settings.tracing_service_name,
        settings.tracing_sample_ratio,
    )
    return provider
