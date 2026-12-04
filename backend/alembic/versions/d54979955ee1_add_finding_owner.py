"""add finding owner

Revision ID: d54979955ee1
Revises: d15e37c9270f
Create Date: 2026-12-04 15:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d54979955ee1"
down_revision: Union[str, Sequence[str], None] = "d15e37c9270f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("findings", sa.Column("owner", sa.String(length=100), nullable=True))
    op.create_index(op.f("ix_findings_owner"), "findings", ["owner"], unique=False)
    op.add_column("finding_events", sa.Column("from_owner", sa.String(length=100), nullable=True))
    op.add_column("finding_events", sa.Column("to_owner", sa.String(length=100), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("finding_events", "to_owner")
    op.drop_column("finding_events", "from_owner")
    op.drop_index(op.f("ix_findings_owner"), table_name="findings")
    op.drop_column("findings", "owner")
