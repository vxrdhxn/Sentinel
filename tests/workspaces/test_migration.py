"""Upgrading a database from before workspaces."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text

from backend.app.models import Base
from tests.postgres import postgres_schema

# Not alembic.ini: its logging setup would turn off the loggers other tests read.
CONFIG = Config()
CONFIG.set_main_option("script_location", "backend/alembic")
BEFORE, AFTER = "e9c4a7b3d2f5", "b2d7f4c8e1a6"


@pytest.fixture
def engine(postgres_database) -> Iterator[Engine]:  # type: ignore[no-untyped-def]
    """The test database as it was before workspaces, empty."""
    engine = create_engine(postgres_database)
    postgres_schema.ready = False

    def clear() -> None:
        Base.metadata.drop_all(engine)
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))

    clear()
    command.upgrade(CONFIG, BEFORE)
    try:
        yield engine
    finally:
        command.upgrade(CONFIG, AFTER)  # so that drop_all knows every table
        clear()
        engine.dispose()


def add_user(connection, email: str, role: str, day: int) -> None:  # type: ignore[no-untyped-def]
    connection.execute(
        text(
            "INSERT INTO users (id, email, password_hash, role, is_active, created_at, updated_at)"
            " VALUES (:id, :email, 'x', :role, true, make_timestamptz(2026, 1, :day, 0, 0, 0),"
            " now())"
        ),
        {"id": uuid4(), "email": email, "role": role, "day": day},
    )


def add_data(connection) -> None:  # type: ignore[no-untyped-def]
    values = {"secret": uuid4(), "scan": uuid4(), "finding": uuid4(), "event": uuid4()}
    for statement in (
        "INSERT INTO repository_targets (id, provider, url) VALUES ('app', 'github', 'u')",
        "INSERT INTO scan_jobs (id, target_id, status, created_at)"
        " VALUES (:scan, 'app', 'completed', now())",
        "INSERT INTO secrets (id, secret_type, fingerprint, created_at, updated_at)"
        " VALUES (:secret, 'api_key', 'f', now(), now())",
        "INSERT INTO findings (id, secret_id, target_id, last_scan_id, source, repository,"
        " confidence, severity, status, created_at, updated_at) VALUES (:finding, :secret, 'app',"
        " :scan, 'git', 'r', 1, 'high', 'discovered', now(), now())",
        "INSERT INTO finding_events (id, finding_id, event_type, actor, created_at)"
        " VALUES (:event, :finding, 'note_added', 'x', now())",
    ):
        connection.execute(text(statement), values)


def owners_of(connection, table: str) -> list[str]:  # type: ignore[no-untyped-def]
    return list(
        connection.scalars(
            text(f"SELECT u.email FROM {table} t JOIN users u ON u.workspace_id = t.workspace_id")
        )
    )


def roles(connection) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return dict(connection.execute(text("SELECT email, role FROM users")).tuples().all())


def test_existing_data_goes_to_the_oldest_admin(engine: Engine) -> None:
    with engine.begin() as connection:
        add_user(connection, "viewer@example.com", "viewer", 1)
        add_user(connection, "second@example.com", "admin", 3)
        add_user(connection, "first@example.com", "admin", 2)
        add_data(connection)

    command.upgrade(CONFIG, AFTER)

    with engine.connect() as connection:
        for table in ("repository_targets", "scan_jobs", "secrets", "findings", "finding_events"):
            assert owners_of(connection, table) == ["first@example.com"], table
        users = connection.execute(
            text(
                "SELECT u.email, u.role, u.is_owner, w.kind, w.server_access FROM users u"
                " JOIN workspaces w ON w.id = u.workspace_id ORDER BY u.created_at"
            )
        ).all()
    assert users == [
        ("viewer@example.com", "admin", True, "personal", False),
        ("first@example.com", "admin", True, "personal", True),
        ("second@example.com", "admin", True, "personal", False),
    ]

    command.downgrade(CONFIG, BEFORE)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT target_id FROM findings")) == "app"
        assert roles(connection) == {
            "viewer@example.com": "viewer",
            "first@example.com": "admin",
            "second@example.com": "viewer",
        }


def test_downgrading_keeps_roles_only_where_the_server_access_is(engine: Engine) -> None:
    """Before workspaces every account saw all data, so an admin of their own workspace
    must not become an admin of everyone's."""
    with engine.begin() as connection:
        add_user(connection, "admin@example.com", "admin", 1)
        add_user(connection, "other@example.com", "viewer", 2)
    command.upgrade(CONFIG, AFTER)
    with engine.begin() as connection:
        for email, role, owner in (
            ("admin-analyst@example.com", "analyst", "admin@example.com"),
            ("other-admin@example.com", "admin", "other@example.com"),
            ("other-analyst@example.com", "analyst", "other@example.com"),
        ):
            connection.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, role, is_active, is_owner,"
                    " workspace_id, created_at, updated_at) SELECT :id, :email, 'x', :role, true,"
                    " false, workspace_id, now(), now() FROM users WHERE email = :owner"
                ),
                {"id": uuid4(), "email": email, "role": role, "owner": owner},
            )

    command.downgrade(CONFIG, BEFORE)

    with engine.connect() as connection:
        assert roles(connection) == {
            "admin@example.com": "admin",
            "admin-analyst@example.com": "analyst",
            "other@example.com": "viewer",
            "other-admin@example.com": "viewer",
            "other-analyst@example.com": "viewer",
        }


def test_data_without_accounts_waits_for_the_first_admin(engine: Engine) -> None:
    with engine.begin() as connection:
        add_data(connection)

    command.upgrade(CONFIG, AFTER)

    with engine.connect() as connection:
        rows = connection.execute(text("SELECT kind, server_access FROM workspaces")).all()
        assert rows == [("team", True)]


def test_an_empty_database_gets_no_workspace(engine: Engine) -> None:
    command.upgrade(CONFIG, AFTER)

    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM workspaces")) == 0
