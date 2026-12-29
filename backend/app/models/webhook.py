from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import WorkspaceOwned


class Webhook(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    """An endpoint notified when scans finish (#150).

    The secret signs every delivery. It is kept in plain text because signing needs it;
    it is returned once, when the webhook is created.
    """

    __tablename__ = "webhooks"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    secret: Mapped[str] = mapped_column(String(100), nullable=False)
    # Comma-separated event names, such as "scan.completed,scan.failed".
    events: Mapped[str] = mapped_column(String(200), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status_code: Mapped[int | None] = mapped_column(Integer)
    last_error: Mapped[str | None] = mapped_column(String(300))
