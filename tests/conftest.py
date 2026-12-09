"""Shared test fixtures.

Database isolation (#99): before anything else is imported, the whole test process is
pointed at TEST_DATABASE_URL (default ``sentinel_test`` on localhost:5433), so no test,
and no app code a test runs, can touch the development database. A test that needs
PostgreSQL asks for ``postgres_engine`` (fresh schema per test) or ``postgres_database``
(the database exists; no schema changes).
"""

import os

import pytest

from backend.app.config import settings
from tests.postgres import (
    UnsafeTestDatabaseError,
    check_test_database_url,
    describe,
    ensure_database,
)

try:
    TEST_DATABASE_URL = check_test_database_url(settings.test_database_url, settings.database_url)
except UnsafeTestDatabaseError as exc:
    raise pytest.UsageError(str(exc)) from None

# Must happen before backend.app.database is imported: it creates the app's engine from
# settings.database_url at import time. The environment variable covers subprocesses.
settings.database_url = TEST_DATABASE_URL.render_as_string(hide_password=False)
os.environ["DATABASE_URL"] = settings.database_url

from collections.abc import Iterator  # noqa: E402

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import URL, Engine  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from backend.app import database  # noqa: E402
from backend.app.auth.dependencies import get_current_user  # noqa: E402
from backend.app.auth.rate_limit import login_rate_limiter  # noqa: E402
from backend.app.auth.roles import Role  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.models.base import Base  # noqa: E402
from backend.app.models.user import User  # noqa: E402
from tests.auth_helpers import ADMIN_EMAIL, make_user  # noqa: E402


@pytest.fixture(scope="session")
def postgres_database() -> URL:
    """The PostgreSQL test database, created if missing. Fails if it is unreachable."""
    # Guard against a module having created the app engine before the redirect above.
    if database.engine.url.database != TEST_DATABASE_URL.database:
        pytest.fail(
            "the app database engine is not bound to the test database; "
            "backend.app.database was imported before tests/conftest.py",
            pytrace=False,
        )
    try:
        ensure_database(TEST_DATABASE_URL)
    except OperationalError:
        pytest.fail(
            f"cannot reach the test database server for {describe(TEST_DATABASE_URL)}. "
            "Start it with `docker compose up -d db`, or set TEST_DATABASE_URL",
            pytrace=False,
        )
    return TEST_DATABASE_URL


@pytest.fixture
def postgres_engine(postgres_database: URL) -> Iterator[Engine]:
    """An engine on the test database with a fresh schema, dropped after the test."""
    engine = create_engine(postgres_database)
    # Tables left by an interrupted run may have an older schema; start clean.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def _fresh_login_rate_limiter() -> Iterator[None]:
    """Failed logins in one test must not throttle another: the limiter is process-wide."""
    login_rate_limiter.reset()
    yield
    login_rate_limiter.reset()


@pytest.fixture(autouse=True)
def _no_exposure_lookups(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scans in tests never ask GitHub, GitLab or Bitbucket about repositories.

    Exposure analysis tests turn it back on with a fake transport.
    """
    monkeypatch.setattr(settings, "exposure_detection_enabled", False)


@pytest.fixture
def admin_user() -> Iterator[User]:
    """Authenticate every request as an admin without issuing a token.

    For tests about endpoint behaviour rather than access control. Opt in per module
    with ``pytestmark = pytest.mark.usefixtures("admin_user")``. Access control itself
    is tested with real tokens in ``tests/backend/test_rbac.py``.
    """
    user = make_user(Role.ADMIN, ADMIN_EMAIL)
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        yield user
    finally:
        app.dependency_overrides.pop(get_current_user, None)
