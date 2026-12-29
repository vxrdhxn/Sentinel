"""Manage the accounts of the team that runs the server, from the command line.

People who sign up get their own workspace, without access to the server's AWS and
Kubernetes credentials, folders or settings. This command manages the one workspace that
has it. The first admin created here starts it, as a team, and owns it; later users join it:

    uv run python -m backend.scripts.manage_users create admin@example.com --role admin
    uv run python -m backend.scripts.manage_users create analyst@example.com --role analyst
    uv run python -m backend.scripts.manage_users set-role analyst@example.com viewer

For an account that signed up on the website, or existed before workspaces:

    uv run python -m backend.scripts.manage_users make-team me@example.com "My team"
    uv run python -m backend.scripts.manage_users grant-server me@example.com

``create`` prompts for the password without echoing it. ``--password-stdin`` reads it
from standard input instead, for automation. The password never appears in arguments.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Callable

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.accounts import new_member, new_owner
from backend.app.api.v1.schemas.auth import RegisterRequest
from backend.app.auth.roles import DEFAULT_ROLE, Role
from backend.app.database import SessionLocal
from backend.app.models.user import User
from backend.app.models.workspace import WORKSPACE_NAME_MAX_LENGTH, Workspace, WorkspaceKind

DEFAULT_TEAM_NAME = "Sentinel"


class CommandError(Exception):
    """A user-facing failure. The message is printed as is."""


def server_workspace(db: Session) -> Workspace | None:
    return db.scalar(select(Workspace).where(Workspace.server_access))


def create_user(db: Session, email: str, password: str, role: Role) -> User:
    """Add an account to the workspace with server access; the first admin starts it."""
    try:
        request = RegisterRequest(email=email, password=password)
    except ValidationError as exc:
        fields = ", ".join(str(error["loc"][0]) for error in exc.errors())
        raise CommandError(f"invalid {fields}") from None

    workspace = server_workspace(db)
    owned = workspace is not None and (
        db.scalar(select(User.id).where(User.workspace_id == workspace.id, User.is_owner))
        is not None
    )
    if not owned and role is not Role.ADMIN:
        raise CommandError("create the first admin before other users (--role admin)")
    if workspace is None:
        user = new_owner(db, request.email, request.password, WorkspaceKind.TEAM, DEFAULT_TEAM_NAME)
        user.workspace.server_access = True
    elif owned and not workspace.is_team:
        raise CommandError(
            f"the account of {workspace.name} is personal; turn it into a team with make-team first"
        )
    else:
        user = new_member(db, request.email, request.password, role, workspace, is_owner=not owned)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise CommandError(f"a user with email {request.email} already exists") from None
    return user


def _find(db: Session, email: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise CommandError(f"no user with email {email}")
    return user


def make_team(db: Session, email: str, name: str) -> User:
    """Turn a personal account into a team it owns, keeping its data."""
    user = _find(db, email)
    name = name.strip()
    if not 1 <= len(name) <= WORKSPACE_NAME_MAX_LENGTH:
        raise CommandError(f"a team name has 1 to {WORKSPACE_NAME_MAX_LENGTH} characters")
    if user.workspace.is_team:
        raise CommandError(f"{user.email} is already in the team {user.workspace.name}")
    user.workspace.kind = WorkspaceKind.TEAM.value
    user.workspace.name = name
    db.commit()
    return user


def grant_server(db: Session, email: str) -> User:
    """Move server access (AWS, Kubernetes, folders, settings) to the account's workspace."""
    user = _find(db, email)
    current = server_workspace(db)
    if current is not None:
        current.server_access = False
        db.flush()  # at most one workspace may have it at any moment
    user.workspace.server_access = True
    db.commit()
    return user


def set_role(db: Session, email: str, role: Role) -> User:
    user = _find(db, email)
    if user.is_owner and role is not Role.ADMIN:
        raise CommandError(f"{user.email} owns their workspace and has to stay an admin")
    user.role = role.value
    db.commit()
    return user


def read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Password: ")
    if getpass.getpass("Repeat password: ") != password:
        raise CommandError("passwords do not match")
    return password


def main(
    argv: list[str] | None = None,
    session_factory: Callable[[], Session] = SessionLocal,
) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    roles = [role.value for role in Role]

    create = commands.add_parser("create", help="create a user")
    create.add_argument("email")
    create.add_argument("--role", choices=roles, default=DEFAULT_ROLE.value)
    create.add_argument("--password-stdin", action="store_true")

    change = commands.add_parser("set-role", help="change an existing user's role")
    change.add_argument("email")
    change.add_argument("role", choices=roles)

    team = commands.add_parser("make-team", help="turn a personal account into a team")
    team.add_argument("email")
    team.add_argument("name", help="the team's name")

    server = commands.add_parser(
        "grant-server", help="give an account's workspace the server's own access"
    )
    server.add_argument("email")

    args = parser.parse_args(argv)
    try:
        with session_factory() as db:
            if args.command == "create":
                password = read_password(args.password_stdin)
                user = create_user(db, args.email, password, Role(args.role))
                print(f"Created {user.email} with role {user.role}")
            elif args.command == "make-team":
                user = make_team(db, args.email, args.name)
                print(f"{user.email} now owns the team {user.workspace.name}")
            elif args.command == "grant-server":
                user = grant_server(db, args.email)
                print(f"The workspace of {user.email} now has server access")
            else:
                user = set_role(db, args.email, Role(args.role))
                print(f"{user.email} now has role {user.role}")
    except CommandError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
