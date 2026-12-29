from typing import Any

from sqlalchemy import JSON, Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDMixin
from backend.app.models.workspace import WorkspaceOwned


class GovernancePolicy(UUIDMixin, TimestampMixin, WorkspaceOwned, Base):
    """A rule every source's findings must meet (backend/app/governance/policies.py)."""

    __tablename__ = "governance_policies"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name", name="uq_governance_policies_workspace_name"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    # Comma-separated finding sources the policy covers; empty: every source.
    sources: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
