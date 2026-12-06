"""add scan cancellation

Revision ID: a3f8e1c6d2b7
Revises: c4e7a9d2b1f6
Create Date: 2026-12-06 09:00:00.000000

Scan cancellation (#113): when a scan execution was cancelled. The ``cancelled``
status itself needs no schema change, statuses are stored as strings.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3f8e1c6d2b7"
down_revision: Union[str, Sequence[str], None] = "c4e7a9d2b1f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "scan_executions",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Cancelled scans have no status to go back to; record them as failed.
    op.execute("UPDATE scan_jobs SET status = 'failed' WHERE status = 'cancelled'")
    op.execute(
        "UPDATE scan_executions SET status = 'failed', failed_at = cancelled_at, "
        "error = 'scan cancelled' WHERE status = 'cancelled'"
    )
    op.drop_column("scan_executions", "cancelled_at")
