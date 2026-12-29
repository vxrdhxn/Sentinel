from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import WorkspaceOwned

if TYPE_CHECKING:
    from backend.app.models.finding import Finding


class SecretType(StrEnum):
    API_KEY = "api_key"
    ACCESS_TOKEN = "access_token"
    CLOUD_CREDENTIAL = "cloud_credential"
    PRIVATE_KEY = "private_key"
    DATABASE_CREDENTIAL = "database_credential"
    AUTH_TOKEN = "auth_token"
    GENERIC_CREDENTIAL = "generic_credential"
    UNKNOWN = "unknown"


class Secret(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    __tablename__ = "secrets"
    __table_args__ = (
        UniqueConstraint("workspace_id", "fingerprint", name="uq_secrets_workspace_fingerprint"),
    )

    secret_type: Mapped[SecretType] = mapped_column(String(50), nullable=False)
    fingerprint: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
    )

    findings: Mapped[list["Finding"]] = relationship(
        back_populates="secret",
        cascade="all, delete-orphan",
    )
