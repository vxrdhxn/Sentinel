"""Structured logging and request ids (#121)."""

import io
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.logging import (
    NO_REQUEST,
    JsonFormatter,
    build_handler,
    configure_logging,
    request_id_var,
)
from backend.app.main import app
from backend.app.request_context import REQUEST_ID_HEADER, RequestContextMiddleware


def capture(log_format: str) -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    logger = logging.getLogger(f"tests.logging.{log_format}")
    logger.handlers = [build_handler(log_format, stream)]  # type: ignore[arg-type]
    logger.propagate = False
    logger.setLevel(logging.DEBUG)
    return logger, stream


def test_json_lines_carry_level_logger_message_and_extra_fields() -> None:
    logger, stream = capture("json")

    logger.warning("scan %s failed", "abc", extra={"scan_id": "abc", "finding_count": 2})

    entry = json.loads(stream.getvalue())
    assert entry["level"] == "WARNING"
    assert entry["logger"] == "tests.logging.json"
    assert entry["message"] == "scan abc failed"
    assert entry["request_id"] == NO_REQUEST
    assert entry["scan_id"] == "abc"
    assert entry["finding_count"] == 2
    assert entry["timestamp"].endswith("+00:00")


def test_json_lines_include_exceptions_on_one_line() -> None:
    logger, stream = capture("json")

    try:
        raise RuntimeError("boom")
    except RuntimeError:
        logger.exception("failed")

    lines = stream.getvalue().splitlines()
    assert len(lines) == 1
    assert "RuntimeError: boom" in json.loads(lines[0])["exception"]


def test_records_carry_the_current_request_id() -> None:
    logger, stream = capture("json")
    token = request_id_var.set("req-123")
    try:
        logger.info("inside")
    finally:
        request_id_var.reset(token)
    logger.info("outside")

    inside, outside = (json.loads(line) for line in stream.getvalue().splitlines())
    assert inside["request_id"] == "req-123"
    assert outside["request_id"] == NO_REQUEST


def test_text_format_includes_the_request_id() -> None:
    logger, stream = capture("text")
    token = request_id_var.set("req-456")
    try:
        logger.info("hello")
    finally:
        request_id_var.reset(token)

    assert "| INFO | tests.logging.text | req-456 | hello" in stream.getvalue()


def test_json_lines_leave_out_uvicorn_color_message() -> None:
    logger, stream = capture("json")

    logger.info("started", extra={"color_message": "[36mstarted[0m"})

    assert "color_message" not in json.loads(stream.getvalue())


def test_json_formatter_serializes_unknown_values() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "msg", None, None)
    record.payload = object()

    assert "payload" in json.loads(JsonFormatter().format(record))


def test_configure_logging_routes_uvicorn_through_one_handler() -> None:
    root = logging.getLogger()
    saved = (list(root.handlers), root.level)
    try:
        configure_logging("debug", "json")

        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
        assert root.level == logging.DEBUG
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
            assert logging.getLogger(name).handlers == []
            assert logging.getLogger(name).propagate
        assert logging.getLogger("uvicorn.access").level == logging.WARNING
    finally:
        root.handlers[:] = saved[0]
        root.setLevel(saved[1])


@pytest.fixture
def probe_client() -> TestClient:
    probe = FastAPI()
    probe.add_middleware(RequestContextMiddleware)

    @probe.get("/probe")
    def read_request_id() -> dict[str, str]:
        logging.getLogger("tests.probe").info("handling")
        return {"request_id": request_id_var.get()}

    @probe.get("/boom")
    def boom() -> None:
        raise RuntimeError("boom")

    return TestClient(probe, raise_server_exceptions=False)


def test_each_request_gets_an_id_in_the_header_and_context(probe_client: TestClient) -> None:
    first = probe_client.get("/probe")
    second = probe_client.get("/probe")

    assert first.headers[REQUEST_ID_HEADER] == first.json()["request_id"]
    assert first.headers[REQUEST_ID_HEADER] != second.headers[REQUEST_ID_HEADER]
    assert request_id_var.get() == NO_REQUEST


def test_a_safe_incoming_request_id_is_reused(probe_client: TestClient) -> None:
    response = probe_client.get("/probe", headers={REQUEST_ID_HEADER: "proxy-abc.123_x"})

    assert response.headers[REQUEST_ID_HEADER] == "proxy-abc.123_x"
    assert response.json()["request_id"] == "proxy-abc.123_x"


@pytest.mark.parametrize("unsafe", ["has space", "line\tbreak", "x" * 129, 'quote"d', ""])
def test_an_unsafe_incoming_request_id_is_replaced(probe_client: TestClient, unsafe: str) -> None:
    response = probe_client.get("/probe", headers={REQUEST_ID_HEADER: unsafe})

    assert response.headers[REQUEST_ID_HEADER] != unsafe
    assert len(response.headers[REQUEST_ID_HEADER]) == 32


def test_access_line_has_no_query_string(
    probe_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="sentinel.access"):
        response = probe_client.get("/probe?token=hunter2")

    [record] = [r for r in caplog.records if r.name == "sentinel.access"]
    assert "hunter2" not in record.getMessage()
    assert record.getMessage().startswith("GET /probe 200 ")
    assert record.path == "/probe"  # type: ignore[attr-defined]
    assert record.status == 200  # type: ignore[attr-defined]
    assert record.request_id == response.headers[REQUEST_ID_HEADER]  # type: ignore[attr-defined]
    # Only the test client's own logger (httpx) sees the full URL.
    ours = [r for r in caplog.records if not r.name.startswith("httpx")]
    assert all("hunter2" not in r.getMessage() for r in ours)


def test_access_line_is_written_for_server_errors(
    probe_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="sentinel.access"):
        probe_client.get("/boom")

    [record] = [r for r in caplog.records if r.name == "sentinel.access"]
    assert record.status == 500  # type: ignore[attr-defined]


def test_the_api_returns_request_ids() -> None:
    response = TestClient(app).get("/health")

    assert REQUEST_ID_HEADER in response.headers
