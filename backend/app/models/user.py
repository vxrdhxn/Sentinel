from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.auth.roles import DEFAULT_ROLE
from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import Workspace


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_users_workspace_owner",
            "workspace_id",
            unique=True,
            postgresql_where=text("is_owner"),
            sqlite_where=text("is_owner"),
        ),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default=DEFAULT_ROLE.value)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    # Created the workspace. In a team, the only one who manages people; always an admin.
    is_owner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Set when the user changes their password; login tokens issued earlier stop working.
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    workspace: Mapped[Workspace] = relationship(lazy="joined", innerjoin=True)
