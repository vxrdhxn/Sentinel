"""Security headers and CORS (#102)."""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.config import Settings, settings
from backend.app.main import CORS_ALLOWED_METHODS, app
from backend.app.security_headers import STATIC_HEADERS, SecurityHeadersMiddleware

client = TestClient(app)
https_client = TestClient(app, base_url="https://testserver")


def assert_static_headers(response) -> None:  # type: ignore[no-untyped-def]
    for name, value in STATIC_HEADERS.items():
        assert response.headers[name] == value, name


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("get", "/api/v1/findings", 401),  # unauthenticated
        ("post", "/api/v1/auth/login", 422),  # validation error
        ("get", "/api/v1/nope", 404),
        ("get", "/openapi.json", 200),
    ],
)
def test_security_headers_are_on_api_responses(method: str, path: str, status: int) -> None:
    response = getattr(client, method)(path)

    assert response.status_code == status
    assert_static_headers(response)


def test_api_responses_are_not_cached() -> None:
    assert client.get("/api/v1/findings").headers["Cache-Control"] == "no-store"
    assert client.post("/api/v1/auth/login", json={}).headers["Cache-Control"] == "no-store"


def test_authenticated_requests_are_not_cached_outside_api_too() -> None:
    response = client.get("/openapi.json", headers={"Authorization": "Bearer x"})
    assert response.headers["Cache-Control"] == "no-store"
    assert "Cache-Control" not in client.get("/openapi.json").headers


def test_hsts_only_over_https() -> None:
    assert "Strict-Transport-Security" not in client.get("/api/v1/findings").headers

    response = https_client.get("/api/v1/findings")

    assert response.headers["Strict-Transport-Security"] == (
        f"max-age={settings.hsts_max_age_seconds}; includeSubDomains"
    )


def test_hsts_can_be_turned_off(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "hsts_max_age_seconds", 0)
    assert "Strict-Transport-Security" not in https_client.get("/api/v1/findings").headers


def test_throttled_login_carries_security_headers(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "login_max_failures_per_ip", 1)
    from backend.app.auth.rate_limit import login_rate_limiter

    login_rate_limiter.record_failure("testclient", "x@example.com")

    response = client.post(
        "/api/v1/auth/login", json={"email": "y@example.com", "password": "secret"}
    )

    assert response.status_code == 429
    assert_static_headers(response)
    assert response.headers["Cache-Control"] == "no-store"


def test_endpoint_cache_control_is_kept_and_other_headers_added() -> None:
    small = FastAPI()

    @small.get("/api/cacheable")
    def cacheable(response: Response) -> dict:
        response.headers["Cache-Control"] = "public, max-age=60"
        return {}

    small.add_middleware(SecurityHeadersMiddleware, hsts_max_age=lambda: 0)

    response = TestClient(small).get("/api/cacheable")

    assert response.headers["Cache-Control"] == "public, max-age=60"
    assert_static_headers(response)


# --- CORS --------------------------------------------------------------------------------


def test_cors_is_off_by_default() -> None:
    assert settings.cors_origins == []
    response = client.get("/api/v1/findings", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers

    preflight = client.options(
        "/api/v1/findings",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_cors_allows_only_the_configured_origins() -> None:
    config = Settings(cors_allowed_origins="https://sentinel.example.com, http://localhost:5173")
    small = FastAPI()

    @small.get("/api/ping")
    def ping() -> dict:
        return {}

    # Mirrors main.py.
    small.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=list(CORS_ALLOWED_METHODS),
        allow_headers=["Authorization", "Content-Type"],
    )
    cors_client = TestClient(small)

    allowed = cors_client.get("/api/ping", headers={"Origin": "http://localhost:5173"})
    refused = cors_client.get("/api/ping", headers={"Origin": "https://evil.example"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in refused.headers
    assert "access-control-allow-credentials" not in allowed.headers


def test_cors_allows_every_method_the_api_uses() -> None:
    used = {method for route in app.routes for method in getattr(route, "methods", set())}

    assert used - {"HEAD", "OPTIONS"} <= set(CORS_ALLOWED_METHODS)


@pytest.mark.parametrize(
    "value",
    ["*", "https://*.example.com", "sentinel.example.com", "https://example.com/app", "ftp://x.y"],
)
def test_cors_configuration_must_list_explicit_origins(value: str) -> None:
    with pytest.raises(ValidationError, match="CORS_ALLOWED_ORIGINS"):
        Settings(cors_allowed_origins=value)
