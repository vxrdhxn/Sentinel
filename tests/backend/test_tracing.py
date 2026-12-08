"""OpenTelemetry tracing (#158), exported to memory instead of an OTLP collector."""

import io
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import Event, ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from backend.app.config import Settings
from backend.app.logging import build_handler
from backend.app.tracing import RedactingSpanExporter, configure_tracing, span
from tests.scans.test_service import (
    SECRET_VALUE,
    FailingScanner,
    FakeScanner,
    RecordingRecorder,
    make_command,
    make_result,
    make_service,
)

TOKEN = "snt_" + "tracing-test-token"


class Traced:
    def __init__(self, provider: TracerProvider, exporter: InMemorySpanExporter, app, engine):  # type: ignore[no-untyped-def]
        self.provider = provider
        self.exporter = exporter
        self.client = TestClient(app)
        self.engine = engine

    def spans(self) -> list[ReadableSpan]:
        self.provider.force_flush()
        return list(self.exporter.get_finished_spans())

    def named(self, name: str) -> list[ReadableSpan]:
        return [s for s in self.spans() if s.name == name]


@pytest.fixture(scope="module")
def traced():  # type: ignore[no-untyped-def]
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

    app = FastAPI()
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE people (email TEXT UNIQUE)"))

    @app.get("/items")
    def items() -> dict[str, int]:
        with engine.connect() as connection:
            count = connection.execute(
                text("SELECT count(*) FROM people WHERE email = :email"), {"email": "a@b.c"}
            ).scalar_one()
        return {"count": count}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    exporter = InMemorySpanExporter()
    provider = configure_tracing(
        app,
        engine,
        Settings(tracing_enabled=True, tracing_service_name="sentinel-test"),
        exporter=exporter,
    )
    assert provider is not None
    if trace.get_tracer_provider() is not provider:
        pytest.skip("another test already set the global tracer provider")
    yield Traced(provider, exporter, app, engine)
    FastAPIInstrumentor.uninstrument_app(app)
    SQLAlchemyInstrumentor().uninstrument()


@pytest.fixture(autouse=True)
def _clear(request):  # type: ignore[no-untyped-def]
    if "traced" in request.fixturenames:
        traced = request.getfixturevalue("traced")
        traced.spans()
        traced.exporter.clear()


def test_tracing_is_off_by_default() -> None:
    app = FastAPI()
    assert Settings().tracing_enabled is False
    assert configure_tracing(app, create_engine("sqlite://"), Settings()) is None
    assert not getattr(app, "_is_instrumented_by_opentelemetry", False)


def test_sample_ratio_is_validated() -> None:
    with pytest.raises(ValueError):
        Settings(tracing_sample_ratio=1.5)


def test_requests_and_queries_are_traced(traced: Traced) -> None:
    response = traced.client.get(
        "/items?q=private-search", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert response.status_code == 200

    spans = traced.spans()
    server = next(s for s in spans if s.kind is trace.SpanKind.SERVER)
    assert server.resource.attributes["service.name"] == "sentinel-test"
    query = next(s for s in spans if "SELECT count(*)" in str(s.attributes.get("db.statement")))
    # A child of the request, with the statement's placeholder and not its value.
    assert query.context.trace_id == server.context.trace_id
    assert ":email" in query.attributes["db.statement"] or "?" in query.attributes["db.statement"]
    exported = json.dumps([s.to_json() for s in spans])
    assert "a@b.c" not in exported
    assert TOKEN not in exported
    assert "private-search" not in exported
    assert server.attributes["http.route"] == "/items"
    # One span per request: no separate spans for ASGI send and receive.
    assert not [s for s in spans if s.name.endswith((" http send", " http receive"))]


def test_health_checks_are_not_traced(traced: Traced) -> None:
    traced.client.get("/health")
    assert [s for s in traced.spans() if s.kind is trace.SpanKind.SERVER] == []


def test_database_error_messages_are_not_exported(traced: Traced) -> None:
    with traced.engine.begin() as connection:
        connection.execute(text("INSERT INTO people VALUES ('dup@example.com')"))
    with pytest.raises(IntegrityError), traced.engine.begin() as connection:
        connection.execute(text("INSERT INTO people VALUES (:e)"), {"e": "dup@example.com"})

    failed = [s for s in traced.spans() if s.status.status_code is StatusCode.ERROR]
    assert failed
    assert all(s.status.description is None for s in failed)


def test_a_scan_is_one_trace_with_its_pipeline(traced: Traced) -> None:
    recorder = RecordingRecorder()
    service, _ = make_service(FakeScanner([make_result()]), recorder=recorder)
    record = service.create_scan(make_command())

    service.execute_scan(record.job.id, make_command())

    root = traced.named("scan.execute")[0]
    assert root.parent is None
    assert root.attributes["sentinel.scan.id"] == str(record.job.id)
    assert root.attributes["sentinel.target.id"] == "repo"
    assert root.attributes["sentinel.scan.status"] == "completed"
    assert root.attributes["sentinel.scan.finding_count"] == 1
    scanner = traced.named("scan.scanner")[0]
    assert scanner.attributes["sentinel.scanner"] == "FakeScanner"
    assert scanner.attributes["sentinel.scanner.result_count"] == 1
    for name in ("scan.scanner", "scan.record_findings", "scan.notify"):
        child = traced.named(name)[0]
        assert child.context.trace_id == root.context.trace_id, name
        assert child.parent is not None


def test_a_failed_scan_records_the_error_type_but_never_its_message(traced: Traced) -> None:
    service, _ = make_service(FailingScanner(), recorder=RecordingRecorder())
    record = service.create_scan(make_command())

    service.execute_scan(record.job.id, make_command())

    root = traced.named("scan.execute")[0]
    assert root.status.status_code is StatusCode.ERROR
    assert root.attributes["sentinel.scan.status"] == "failed"
    scanner = traced.named("scan.scanner")[0]
    assert scanner.status.status_code is StatusCode.ERROR
    assert scanner.attributes["error.type"] == "RuntimeError"
    assert SECRET_VALUE not in json.dumps([s.to_json() for s in traced.spans()])


def test_span_helper_does_not_record_exception_messages(traced: Traced) -> None:
    with pytest.raises(ValueError), span("work"):
        raise ValueError(SECRET_VALUE)
    work = traced.named("work")[0]
    assert work.events == ()
    assert SECRET_VALUE not in work.to_json()


def test_redacting_exporter_keeps_only_the_exception_type() -> None:
    inner = InMemorySpanExporter()
    original = ReadableSpan(
        name="GET /x",
        status=Status(StatusCode.ERROR, f"failed: {SECRET_VALUE}"),
        events=[
            Event(
                "exception",
                attributes={
                    "exception.type": "KeyError",
                    "exception.message": SECRET_VALUE,
                    "exception.stacktrace": f"KeyError: {SECRET_VALUE}",
                },
            )
        ],
    )
    RedactingSpanExporter(inner).export([original])
    (exported,) = inner.get_finished_spans()
    assert exported.status.status_code is StatusCode.ERROR
    assert exported.status.description is None
    assert dict(exported.events[0].attributes) == {"exception.type": "KeyError"}


def test_json_logs_carry_the_trace_id(traced: Traced) -> None:
    stream = io.StringIO()
    logger = logging.getLogger("sentinel.tracing-test")
    logger.addHandler(build_handler("json", stream))
    try:
        with span("logged") as current:
            logger.warning("inside")
        logger.warning("outside")
    finally:
        logger.handlers.clear()

    inside, outside = (json.loads(line) for line in stream.getvalue().splitlines())
    context = current.get_span_context()
    assert inside["trace_id"] == format(context.trace_id, "032x")
    assert inside["span_id"] == format(context.span_id, "016x")
    assert "trace_id" not in outside
