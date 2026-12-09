"""add finding context

Revision ID: a8d3e6f1c2b4
Revises: f7a2c9e4b1d8
Create Date: 2026-12-09 15:00:00.000000

Context analysis: file context, presence in the current tree, the commit that introduced
a finding, and a keyed fingerprint of the secret value to link occurrences.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a8d3e6f1c2b4"
down_revision: Union[str, Sequence[str], None] = "f7a2c9e4b1d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("findings", sa.Column("file_context", sa.String(length=30), nullable=True))
    op.add_column("findings", sa.Column("in_current_tree", sa.Boolean(), nullable=True))
    op.add_column("findings", sa.Column("commit_sha", sa.String(length=64), nullable=True))
    op.add_column("findings", sa.Column("commit_author", sa.String(length=200), nullable=True))
    op.add_column("findings", sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("findings", sa.Column("value_fingerprint", sa.String(length=64), nullable=True))
    op.create_index(op.f("ix_findings_file_context"), "findings", ["file_context"], unique=False)
    op.create_index(
        op.f("ix_findings_value_fingerprint"), "findings", ["value_fingerprint"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_findings_value_fingerprint"), table_name="findings")
    op.drop_index(op.f("ix_findings_file_context"), table_name="findings")
    op.drop_column("findings", "value_fingerprint")
    op.drop_column("findings", "committed_at")
    op.drop_column("findings", "commit_author")
    op.drop_column("findings", "commit_sha")
    op.drop_column("findings", "in_current_tree")
    op.drop_column("findings", "file_context")
