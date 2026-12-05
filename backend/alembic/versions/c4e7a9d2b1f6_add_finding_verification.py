"""add finding verification

Revision ID: c4e7a9d2b1f6
Revises: f3b9d6a2c4e1
Create Date: 2026-12-05 12:00:00.000000

Remediation verification by rescanning (#98): what scans found out about a finding,
and the verification change recorded on audit events.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e7a9d2b1f6"
down_revision: Union[str, Sequence[str], None] = "f3b9d6a2c4e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("findings", sa.Column("verification_status", sa.String(length=30), nullable=True))
    op.create_index(
        op.f("ix_findings_verification_status"),
        "findings",
        ["verification_status"],
        unique=False,
    )
    op.add_column("findings", sa.Column("verification_scan_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_findings_verification_scan_id_scan_jobs",
        "findings",
        "scan_jobs",
        ["verification_scan_id"],
        ["id"],
    )
    op.add_column(
        "findings",
        sa.Column("verification_updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "finding_events", sa.Column("from_verification", sa.String(length=30), nullable=True)
    )
    op.add_column(
        "finding_events", sa.Column("to_verification", sa.String(length=30), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("finding_events", "to_verification")
    op.drop_column("finding_events", "from_verification")
    op.drop_column("findings", "verification_updated_at")
    op.drop_constraint("fk_findings_verification_scan_id_scan_jobs", "findings", type_="foreignkey")
    op.drop_column("findings", "verification_scan_id")
    op.drop_index(op.f("ix_findings_verification_status"), table_name="findings")
    op.drop_column("findings", "verification_status")
