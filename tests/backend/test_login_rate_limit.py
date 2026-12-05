"""Login throttling (#102): per client IP and per account, 429 with Retry-After."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.auth.rate_limit import LoginRateLimiter
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base
from tests.auth_helpers import PASSWORD, create_user

EMAIL = "alice@example.com"


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def limiter(clock: Clock, **overrides: object) -> LoginRateLimiter:
    options: dict[str, object] = {
        "enabled": True,
        "max_failures_per_account": 3,
        "max_failures_per_ip": 5,
        "window_seconds": 60,
        "clock": clock,
    }
    options.update(overrides)
    return LoginRateLimiter(**options)  # type: ignore[arg-type]


# --- Limiter -----------------------------------------------------------------------------


def test_account_is_throttled_after_its_limit(clock: Clock) -> None:
    limits = limiter(clock)
    for _ in range(3):
        assert limits.check("1.1.1.1", EMAIL) is None
        limits.record_failure("1.1.1.1", EMAIL)
        clock.now += 1

    throttle = limits.check("1.1.1.1", EMAIL)

    assert throttle is not None and throttle.scope == "account"
    assert throttle.retry_after == 57  # first failure at 1000, window 60, now 1003
    # Another address does not help: the account limit follows the account.
    assert limits.check("2.2.2.2", EMAIL) is not None
    assert limits.check("1.1.1.1", "bob@example.com") is None


def test_window_slides(clock: Clock) -> None:
    limits = limiter(clock)
    for _ in range(3):
        limits.record_failure("1.1.1.1", EMAIL)
        clock.now += 10  # failures at 1000, 1010, 1020

    clock.now = 1060  # the first failure has left the window
    assert limits.check("1.1.1.1", EMAIL) is None
    limits.record_failure("1.1.1.1", EMAIL)
    assert limits.check("1.1.1.1", EMAIL).retry_after == 10  # type: ignore[union-attr]


def test_ip_is_throttled_across_accounts(clock: Clock) -> None:
    limits = limiter(clock)
    for number in range(5):
        limits.record_failure("1.1.1.1", f"user{number}@example.com")

    throttle = limits.check("1.1.1.1", "someone-else@example.com")

    assert throttle is not None and throttle.scope == "ip"
    assert limits.check("2.2.2.2", "someone-else@example.com") is None


def test_success_clears_the_account_but_not_the_ip(clock: Clock) -> None:
    limits = limiter(clock, max_failures_per_ip=3)
    for _ in range(3):
        limits.record_failure("1.1.1.1", EMAIL)

    limits.record_success(EMAIL)

    assert limits.check("2.2.2.2", EMAIL) is None
    assert limits.check("1.1.1.1", EMAIL).scope == "ip"  # type: ignore[union-attr]


def test_disabled_limiter_never_throttles_or_records(clock: Clock) -> None:
    limits = limiter(clock, enabled=False)
    for _ in range(50):
        limits.record_failure("1.1.1.1", EMAIL)

    assert limits.check("1.1.1.1", EMAIL) is None
    assert limits._failures == {}


def test_checks_do_not_grow_memory_and_failures_are_bounded(clock: Clock) -> None:
    limits = limiter(clock, max_keys=10)
    for number in range(100):
        limits.check(f"10.0.0.{number}", f"user{number}@example.com")
    assert limits._failures == {}

    for number in range(100):
        limits.record_failure(f"10.0.0.{number}", f"user{number}@example.com")
    assert len(limits._failures) <= 10


def test_limits_follow_settings_when_not_given(clock: Clock, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "login_max_failures_per_account", 1)
    limits = LoginRateLimiter(clock=clock)
    limits.record_failure("1.1.1.1", EMAIL)
    assert limits.check("1.1.1.1", EMAIL) is not None

    monkeypatch.setattr(settings, "login_rate_limit_enabled", False)
    assert limits.check("1.1.1.1", EMAIL) is None


# --- Login endpoint ----------------------------------------------------------------------


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        create_user(db, Role.VIEWER, EMAIL)

    def override_get_db() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def login(client: TestClient, password: str, email: str = EMAIL, **headers: str):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}, headers=headers
    )


def test_repeated_failed_logins_are_throttled_with_429(client: TestClient) -> None:
    for _ in range(settings.login_max_failures_per_account):
        assert login(client, "wrong-password").status_code == 401

    response = login(client, "wrong-password")

    assert response.status_code == 429
    retry_after = int(response.headers["Retry-After"])
    assert 0 < retry_after <= settings.login_failure_window_seconds
    assert response.json()["detail"] == "Too many failed sign-in attempts. Try again in 15 minutes."


def test_throttled_account_is_refused_even_with_the_right_password(client: TestClient) -> None:
    for _ in range(settings.login_max_failures_per_account):
        login(client, "wrong-password")

    response = login(client, PASSWORD)

    assert response.status_code == 429
    assert "access_token" not in response.text


def test_email_case_and_spaces_do_not_bypass_the_account_limit(client: TestClient) -> None:
    for variant in ["ALICE@example.com", " alice@EXAMPLE.com", "Alice@Example.com "] * 2:
        login(client, "wrong-password", email=variant)

    assert login(client, "wrong-password").status_code == 429


def test_unknown_accounts_count_against_the_ip(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "login_max_failures_per_ip", 3)
    for number in range(3):
        assert login(client, "x", email=f"nobody{number}@example.com").status_code == 401

    assert login(client, PASSWORD).status_code == 429


def test_successful_login_resets_the_account_count(client: TestClient) -> None:
    limit = settings.login_max_failures_per_account
    for _ in range(limit - 1):
        login(client, "wrong-password")
    assert login(client, PASSWORD).status_code == 200

    for _ in range(limit - 1):
        assert login(client, "wrong-password").status_code == 401
    assert login(client, PASSWORD).status_code == 200


def test_forwarded_for_header_is_not_trusted_by_the_app(client: TestClient) -> None:
    # Only uvicorn's proxy-header handling (with FORWARDED_ALLOW_IPS) may change the
    # client address; a header sent straight to the app changes nothing.
    for number in range(settings.login_max_failures_per_account):
        login(client, "wrong-password", **{"X-Forwarded-For": f"203.0.113.{number}"})

    assert login(client, "wrong-password").status_code == 429


def test_limits_can_be_disabled(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "login_rate_limit_enabled", False)
    for _ in range(settings.login_max_failures_per_account * 3):
        assert login(client, "wrong-password").status_code == 401
    assert login(client, PASSWORD).status_code == 200
