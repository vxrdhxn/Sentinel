"""Creating accounts: every account is made together with, or inside, a workspace."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.auth.roles import Role
from backend.app.auth.security import hash_password
from backend.app.models.user import User
from backend.app.models.workspace import WORKSPACE_NAME_MAX_LENGTH, Workspace, WorkspaceKind


def new_owner(
    db: Session, email: str, password: str, kind: WorkspaceKind, name: str | None = None
) -> User:
    """A new workspace and the account that owns it (not committed).

    Owners are admins: of a personal workspace, or of the team they are starting.
    """
    workspace = Workspace(
        kind=kind.value, name=(name or email)[:WORKSPACE_NAME_MAX_LENGTH], server_access=False
    )
    db.add(workspace)
    return new_member(db, email, password, Role.ADMIN, workspace, is_owner=True)


def new_member(
    db: Session,
    email: str,
    password: str,
    role: Role,
    workspace: Workspace,
    *,
    is_owner: bool = False,
) -> User:
    """A new account in ``workspace`` (not committed)."""
    user = User(
        email=email,
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
        is_owner=is_owner,
        workspace=workspace,
    )
    db.add(user)
    return user
