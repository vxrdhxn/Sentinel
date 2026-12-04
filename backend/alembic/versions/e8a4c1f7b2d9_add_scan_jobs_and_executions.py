"""add scan jobs and executions

Revision ID: e8a4c1f7b2d9
Revises: a61f9c2d8e40, d54979955ee1
Create Date: 2026-12-04 18:00:00.000000

Also merges the two heads left on main by #61 (users) and #62 (finding owner).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e8a4c1f7b2d9"
down_revision: Union[str, Sequence[str], None] = ("a61f9c2d8e40", "d54979955ee1")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "scan_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("target_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["target_id"], ["repository_targets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scan_jobs_target_id"), "scan_jobs", ["target_id"], unique=False)
    op.create_index(op.f("ix_scan_jobs_status"), "scan_jobs", ["status"], unique=False)
    op.create_index("ix_scan_jobs_created_at_id", "scan_jobs", ["created_at", "id"], unique=False)

    op.create_table(
        "scan_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scan_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finding_count", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["scan_id"], ["scan_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scan_id"),
    )

    op.add_column("findings", sa.Column("last_scan_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_findings_last_scan_id"), "findings", ["last_scan_id"], unique=False)
    op.create_foreign_key(
        "fk_findings_last_scan_id_scan_jobs",
        "findings",
        "scan_jobs",
        ["last_scan_id"],
        ["id"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("fk_findings_last_scan_id_scan_jobs", "findings", type_="foreignkey")
    op.drop_index(op.f("ix_findings_last_scan_id"), table_name="findings")
    op.drop_column("findings", "last_scan_id")
    op.drop_table("scan_executions")
    op.drop_index("ix_scan_jobs_created_at_id", table_name="scan_jobs")
    op.drop_index(op.f("ix_scan_jobs_status"), table_name="scan_jobs")
    op.drop_index(op.f("ix_scan_jobs_target_id"), table_name="scan_jobs")
    op.drop_table("scan_jobs")
