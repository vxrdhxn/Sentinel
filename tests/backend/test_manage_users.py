import io
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.accounts import new_owner
from backend.app.auth.roles import Role
from backend.app.auth.security import verify_password
from backend.app.models.base import Base
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceKind
from backend.scripts.manage_users import main
from tests.auth_helpers import TEST_WORKSPACE_ID, create_user

PASSWORD = "correct-horse-battery"
OWNER = "owner@example.com"


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as db:
        create_user(db, Role.ADMIN, OWNER)
    try:
        yield factory
    finally:
        engine.dispose()


def run(session_factory, *argv: str, stdin: str = "") -> int:  # type: ignore[no-untyped-def]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("sys.stdin", io.StringIO(stdin))
        return main(list(argv), session_factory=session_factory)


def stored(session_factory, email: str) -> User | None:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        return db.scalar(select(User).where(User.email == email))


def test_create_admin_from_stdin(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    code = run(
        session_factory,
        "create",
        " Admin@Example.com ",
        "--role",
        "admin",
        "--password-stdin",
        stdin=PASSWORD + "\n",
    )

    user = stored(session_factory, "admin@example.com")
    assert code == 0
    assert user is not None and user.role == "admin" and user.is_active
    assert verify_password(PASSWORD, user.password_hash)
    assert PASSWORD not in capsys.readouterr().out


def test_create_defaults_to_viewer(session_factory) -> None:  # type: ignore[no-untyped-def]
    run(session_factory, "create", "v@example.com", "--password-stdin", stdin=PASSWORD)

    assert stored(session_factory, "v@example.com").role == "viewer"


def test_create_prompts_for_matching_passwords(session_factory, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    answers = iter([PASSWORD, "something-else"])
    monkeypatch.setattr("getpass.getpass", lambda prompt: next(answers))

    code = run(session_factory, "create", "a@example.com")

    assert code == 1
    assert "passwords do not match" in capsys.readouterr().err
    assert stored(session_factory, "a@example.com") is None


@pytest.mark.parametrize(
    ("email", "password", "message"),
    [("not-an-email", PASSWORD, "invalid email"), ("a@example.com", "short", "invalid password")],
)
def test_create_validates_input(session_factory, capsys, email, password, message) -> None:  # type: ignore[no-untyped-def]
    code = run(session_factory, "create", email, "--password-stdin", stdin=password)

    assert code == 1
    assert message in capsys.readouterr().err


def test_create_rejects_duplicate_email(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    run(session_factory, "create", "a@example.com", "--password-stdin", stdin=PASSWORD)

    code = run(session_factory, "create", "a@example.com", "--password-stdin", stdin=PASSWORD)

    assert code == 1
    assert "already exists" in capsys.readouterr().err


def test_set_role(session_factory) -> None:  # type: ignore[no-untyped-def]
    run(session_factory, "create", "a@example.com", "--password-stdin", stdin=PASSWORD)

    assert run(session_factory, "set-role", "A@example.com", "analyst") == 0
    assert stored(session_factory, "a@example.com").role == "analyst"


def test_set_role_for_unknown_user(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    assert run(session_factory, "set-role", "ghost@example.com", "admin") == 1
    assert "no user" in capsys.readouterr().err


def test_unknown_role_is_rejected(session_factory) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(SystemExit):
        run(session_factory, "set-role", "a@example.com", "superuser")


# --- workspaces -----------------------------------------------------------------------


def test_new_users_join_the_team_that_runs_the_server(session_factory) -> None:  # type: ignore[no-untyped-def]
    run(session_factory, "create", "v@example.com", "--password-stdin", stdin=PASSWORD)

    user = stored(session_factory, "v@example.com")
    assert user.workspace_id == TEST_WORKSPACE_ID
    assert not user.is_owner


def test_the_first_admin_starts_and_owns_that_team(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        db.delete(db.scalar(select(User).where(User.email == OWNER)))
        db.delete(db.get(Workspace, TEST_WORKSPACE_ID))
        db.commit()

    viewer = run(session_factory, "create", "v@example.com", "--password-stdin", stdin=PASSWORD)
    admin = ["create", "a@example.com", "--role", "admin", "--password-stdin"]

    assert viewer == 1
    assert "first admin" in capsys.readouterr().err
    assert run(session_factory, *admin, stdin=PASSWORD) == 0
    user = stored(session_factory, "a@example.com")
    assert user.is_owner and user.workspace.is_team and user.workspace.server_access


def test_the_owner_stays_an_admin(session_factory, capsys) -> None:  # type: ignore[no-untyped-def]
    assert run(session_factory, "set-role", OWNER, "viewer") == 1
    assert "has to stay an admin" in capsys.readouterr().err


def test_a_personal_account_becomes_a_team_with_server_access(session_factory) -> None:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        new_owner(db, "me@example.com", PASSWORD, WorkspaceKind.PERSONAL)
        db.commit()

    assert run(session_factory, "make-team", "me@example.com", "Platform") == 0
    assert run(session_factory, "grant-server", "me@example.com") == 0

    mine = stored(session_factory, "me@example.com").workspace
    assert (mine.name, mine.is_team, mine.server_access) == ("Platform", True, True)
    assert not stored(session_factory, OWNER).workspace.server_access
    assert run(session_factory, "make-team", OWNER, "Again") == 1
