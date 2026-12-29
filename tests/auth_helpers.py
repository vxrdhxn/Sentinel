"""Helpers for authenticating test requests."""

from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.auth.roles import Role
from backend.app.auth.security import hash_password
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceKind

ADMIN_EMAIL = "admin@example.com"
PASSWORD = "correct-horse-battery"
TEST_WORKSPACE_ID = UUID("00000000-0000-4000-8000-000000000001")
"""The workspace tests work in unless they say otherwise. ``tests/conftest.py`` adds its row
to every test database."""


def make_workspace(
    workspace_id: UUID = TEST_WORKSPACE_ID,
    *,
    kind: WorkspaceKind = WorkspaceKind.TEAM,
    server_access: bool = True,
) -> Workspace:
    return Workspace(
        id=workspace_id, kind=kind.value, name="Test team", server_access=server_access
    )


def make_user(role: Role, email: str | None = None) -> User:
    """An in-memory user, for overriding ``get_current_user``."""
    return User(
        id=uuid4(),
        email=email or f"{role.value}@example.com",
        password_hash="not-used",
        role=role.value,
        is_active=True,
        is_owner=role is Role.ADMIN,
        workspace_id=TEST_WORKSPACE_ID,
        workspace=make_workspace(),
    )


def create_user(db: Session, role: Role, email: str | None = None) -> User:
    """Store a user of the test workspace who can log in with ``PASSWORD``.

    The first admin owns the workspace, so they can also manage people.
    """
    owned = db.scalar(select(User.id).where(User.workspace_id == TEST_WORKSPACE_ID, User.is_owner))
    user = User(
        email=email or f"{role.value}@example.com",
        password_hash=hash_password(PASSWORD),
        role=role.value,
        is_active=True,
        is_owner=role is Role.ADMIN and owned is None,
        workspace_id=TEST_WORKSPACE_ID,
    )
    db.add(user)
    db.commit()
    db.refresh(user)  # loaded attributes stay readable after the session closes
    return user


def bearer(client: TestClient, email: str) -> dict[str, str]:
    """Log in through the API and return the Authorization header."""
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
