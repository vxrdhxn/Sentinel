"""Test database safety checks and setup (#99).

The test suite creates and drops tables. It must never do that to the development
database, which the Docker Compose backend uses. ``tests/conftest.py`` validates
``TEST_DATABASE_URL`` with ``check_test_database_url`` and points the whole test process
at it before any engine is created.
"""

from __future__ import annotations

import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, ProgrammingError

# "test" as a whole word of the name: sentinel_test, test_sentinel, sentinel-test-2.
_TEST_WORD = re.compile(r"(^|[_-])test([_-]|$|\d)")
# Restricts names to plain identifiers, so CREATE DATABASE needs no escaping.
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_-]+$")


class UnsafeTestDatabaseError(Exception):
    """The configured test database could be a real one. The message says why."""


def describe(url: URL) -> str:
    """A URL for messages, password hidden."""
    return url.render_as_string(hide_password=True)


def check_test_database_url(test_url: str, development_url: str) -> URL:
    """Return the parsed test URL, or raise if destroying its tables could lose data."""
    try:
        url = make_url(test_url)
    except ArgumentError:
        raise UnsafeTestDatabaseError("TEST_DATABASE_URL is not a valid database URL") from None

    if not url.drivername.startswith("postgresql"):
        raise UnsafeTestDatabaseError(
            f"TEST_DATABASE_URL must be a PostgreSQL URL, got {url.drivername!r}"
        )
    name = url.database or ""
    if not _SAFE_NAME.match(name) or not _TEST_WORD.search(name.lower()):
        raise UnsafeTestDatabaseError(
            f"refusing to use {describe(url)} for tests: the database name must contain "
            f"'test' as a word (for example sentinel_test), got {name!r}"
        )

    try:
        development = make_url(development_url)
    except ArgumentError:
        return url
    if (development.host, development.port, development.database) == (
        url.host,
        url.port,
        url.database,
    ):
        raise UnsafeTestDatabaseError(
            f"refusing to use {describe(url)} for tests: it is the development database "
            "(DATABASE_URL). Set TEST_DATABASE_URL to a separate database"
        )
    return url


def ensure_database(url: URL) -> bool:
    """Create the database if it does not exist. Returns True if it was created.

    Connects to the server's ``postgres`` maintenance database to do so.
    """
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": url.database},
            ).scalar()
            if exists:
                return False
            try:
                # The name was checked against _SAFE_NAME, so quoting it is enough.
                connection.execute(text(f'CREATE DATABASE "{url.database}"'))
            except ProgrammingError:
                # Created concurrently by another test process.
                return False
            return True
    finally:
        admin.dispose()


class PostgresSchema:
    """Whether the test database has the current tables, so they need not be created again.

    A test that changes the tables themselves sets ``ready`` to ``False``.
    """

    ready = False


postgres_schema = PostgresSchema()
