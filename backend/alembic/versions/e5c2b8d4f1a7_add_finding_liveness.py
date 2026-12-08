"""add finding liveness

Revision ID: e5c2b8d4f1a7
Revises: c7e2a4f9d1b6
Create Date: 2026-12-08 12:00:00.000000

Whether a finding's credential was accepted by its provider (#156).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5c2b8d4f1a7"
down_revision: Union[str, Sequence[str], None] = "c7e2a4f9d1b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("findings", sa.Column("liveness", sa.String(length=20), nullable=True))
    op.add_column(
        "findings", sa.Column("liveness_checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(op.f("ix_findings_liveness"), "findings", ["liveness"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_findings_liveness"), table_name="findings")
    op.drop_column("findings", "liveness_checked_at")
    op.drop_column("findings", "liveness")
