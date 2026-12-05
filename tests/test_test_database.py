"""The test database guard (#99): destructive test setup only runs on a test database."""

from __future__ import annotations

import pytest

from backend.app import database
from backend.app.config import settings
from tests.postgres import UnsafeTestDatabaseError, check_test_database_url

DEV = "postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel"


def url(name: str, host: str = "localhost", port: int = 5433) -> str:
    return f"postgresql+psycopg2://postgres:postgres@{host}:{port}/{name}"


@pytest.mark.parametrize(
    "name",
    ["sentinel_test", "test_sentinel", "test", "sentinel-test", "sentinel_test2", "SENTINEL_TEST"],
)
def test_accepts_test_database_names(name: str) -> None:
    assert check_test_database_url(url(name), DEV).database == name


@pytest.mark.parametrize(
    "name",
    ["sentinel", "postgres", "latest", "contest_db", "sentineltest", "", 'x_test"; DROP'],
)
def test_refuses_names_that_do_not_look_like_test_databases(name: str) -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="must contain 'test'"):
        check_test_database_url(url(name), DEV)


def test_refuses_the_development_database_even_with_a_test_name() -> None:
    dev = url("sentinel_test")
    with pytest.raises(UnsafeTestDatabaseError, match="is the development database"):
        check_test_database_url(dev, dev)


def test_same_name_on_another_server_is_allowed() -> None:
    assert check_test_database_url(url("sentinel_test", port=5432), url("sentinel_test"))


def test_refuses_non_postgres_urls() -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="PostgreSQL"):
        check_test_database_url("sqlite:///sentinel_test.db", DEV)


def test_refuses_invalid_urls() -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="not a valid"):
        check_test_database_url("not a url", DEV)


def test_messages_hide_the_password() -> None:
    with pytest.raises(UnsafeTestDatabaseError) as error:
        check_test_database_url("postgresql://user:hunter2@localhost/sentinel", DEV)
    assert "hunter2" not in str(error.value)


def test_test_process_uses_the_test_database() -> None:
    """tests/conftest.py redirects settings and the app engine before they are used."""
    configured = check_test_database_url(settings.test_database_url, DEV)
    assert settings.database_url.endswith(f"/{configured.database}")
    assert database.engine.url.database == configured.database
