"""add scan exposure

Revision ID: b5e9d2a7c3f1
Revises: a8d3e6f1c2b4
Create Date: 2026-12-09 18:00:00.000000

Exposure analysis: the exposure each scan's findings were scored with, its source and why.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b5e9d2a7c3f1"
down_revision: Union[str, Sequence[str], None] = "a8d3e6f1c2b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("scan_executions", sa.Column("exposure", sa.String(length=20), nullable=True))
    op.add_column(
        "scan_executions", sa.Column("exposure_source", sa.String(length=20), nullable=True)
    )
    op.add_column(
        "scan_executions", sa.Column("exposure_reason", sa.String(length=300), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("scan_executions", "exposure_reason")
    op.drop_column("scan_executions", "exposure_source")
    op.drop_column("scan_executions", "exposure")
