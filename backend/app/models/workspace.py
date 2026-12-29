from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDMixin

WORKSPACE_NAME_MAX_LENGTH = 100


class WorkspaceKind(StrEnum):
    PERSONAL = "personal"
    """One account, its owner. Nobody can be invited."""
    TEAM = "team"
    """An owner and the teammates they invite."""


class Workspace(UUIDMixin, TimestampMixin, Base):
    """Who a set of data belongs to. Every account is in exactly one workspace."""

    __tablename__ = "workspaces"
    __table_args__ = (
        # At most one workspace may use the server's own credentials.
        Index(
            "uq_workspaces_server_access",
            "server_access",
            unique=True,
            postgresql_where=text("server_access"),
            sqlite_where=text("server_access"),
        ),
    )

    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(WORKSPACE_NAME_MAX_LENGTH), nullable=False)
    # AWS, Kubernetes, folders on the server, the private repository token, Git platform
    # events, plugins and the settings page act as whoever runs the server, so only that
    # person's workspace may use them. Set from the command line, never through the API.
    server_access: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    @property
    def is_team(self) -> bool:
        return self.kind == WorkspaceKind.TEAM


class WorkspaceOwned:
    """Mixin for every table whose rows belong to one workspace.

    ``backend.app.workspaces.scope`` filters all queries on these tables by the session's
    workspace, sets the column on new rows, and refuses to run without a workspace.
    """

    @declared_attr
    def workspace_id(cls) -> Mapped[UUID]:  # noqa: N805
        return mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)


class WorkspaceInvite(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    """An invitation to join a team, used once through a link the owner sends.

    Only a hash of the link's token is stored, so the link is shown once.
    """

    __tablename__ = "workspace_invites"

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
