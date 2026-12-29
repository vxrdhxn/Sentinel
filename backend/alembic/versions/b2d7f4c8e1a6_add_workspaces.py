"""add workspaces: every account and all data belong to one

Revision ID: b2d7f4c8e1a6
Revises: e9c4a7b3d2f5
Create Date: 2026-12-28 12:00:00.000000

Until now every account saw all data. This gives each existing account its own personal
workspace, which it owns as an admin. All existing data, and access to the server's own
credentials, goes to the workspace of the oldest admin (the oldest account if there is no
admin). ``backend.scripts.manage_users`` can turn it into a team or move server access.

Target and rule ids, policy names and secret fingerprints become unique per workspace.
Downgrading fails, changing nothing, if two workspaces share one of those. It is lossy:
accounts outside the workspace with server access become viewers. Promote them afterwards
with ``python -m backend.scripts.manage_users set-role``.
"""

import uuid
from datetime import UTC, datetime
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2d7f4c8e1a6"
down_revision: Union[str, Sequence[str], None] = "e9c4a7b3d2f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OWNED = (
    "repository_targets",
    "scan_jobs",
    "scan_executions",
    "secrets",
    "findings",
    "finding_events",
    "finding_ai_analyses",
    "platform_checks",
    "detection_rules",
    "governance_policies",
    "webhooks",
)
# Their primary key starts with workspace_id, so they need no index of its own.
KEYED_BY_WORKSPACE = ("repository_targets", "detection_rules")


def _move_existing_data() -> None:
    connection = op.get_bind()
    now = datetime.now(UTC)
    workspaces = sa.table(
        "workspaces",
        sa.column("id", sa.Uuid),
        sa.column("kind", sa.String),
        sa.column("name", sa.String),
        sa.column("server_access", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    def add(name: str, kind: str, server_access: bool) -> uuid.UUID:
        workspace_id = uuid.uuid4()
        connection.execute(
            workspaces.insert().values(
                id=workspace_id,
                kind=kind,
                name=name[:100],
                server_access=server_access,
                created_at=now,
                updated_at=now,
            )
        )
        return workspace_id

    users = connection.execute(
        sa.text("SELECT id, email FROM users ORDER BY (role = 'admin') DESC, created_at, id")
    ).all()
    main_workspace = None
    for user_id, email in users:
        workspace_id = add(email, "personal", main_workspace is None)
        main_workspace = main_workspace or workspace_id
        connection.execute(
            sa.text(
                "UPDATE users SET workspace_id = :workspace, is_owner = true, role = 'admin' "
                "WHERE id = :user"
            ),
            {"workspace": workspace_id, "user": user_id},
        )

    has_data = any(
        connection.scalar(sa.text(f"SELECT EXISTS (SELECT 1 FROM {table})")) for table in OWNED
    )
    if has_data and main_workspace is None:
        # Data but no accounts: the first admin created from the command line will own it.
        main_workspace = add("Sentinel", "team", True)
    if main_workspace is not None:
        for table in OWNED:
            connection.execute(
                sa.text(f"UPDATE {table} SET workspace_id = :workspace"),
                {"workspace": main_workspace},
            )


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "workspaces",
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("server_access", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_workspaces_server_access",
        "workspaces",
        ["server_access"],
        unique=True,
        postgresql_where=sa.text("server_access"),
    )
    op.add_column("users", sa.Column("workspace_id", sa.Uuid(), nullable=True))
    op.add_column(
        "users", sa.Column("is_owner", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    for table in OWNED:
        op.add_column(table, sa.Column("workspace_id", sa.Uuid(), nullable=True))

    _move_existing_data()

    for table in ("users", *OWNED):
        op.alter_column(table, "workspace_id", nullable=False)
        op.create_foreign_key(
            f"{table}_workspace_id_fkey", table, "workspaces", ["workspace_id"], ["id"]
        )
        if table not in KEYED_BY_WORKSPACE:
            op.create_index(op.f(f"ix_{table}_workspace_id"), table, ["workspace_id"], unique=False)
    op.alter_column("users", "is_owner", server_default=None)
    op.create_index(
        "uq_users_workspace_owner",
        "users",
        ["workspace_id"],
        unique=True,
        postgresql_where=sa.text("is_owner"),
    )

    # Ids and names are unique inside a workspace, no longer across the server.
    op.drop_constraint("scan_jobs_target_id_fkey", "scan_jobs", type_="foreignkey")
    op.drop_constraint("fk_findings_target_id_repository_targets", "findings", type_="foreignkey")
    op.drop_constraint("repository_targets_pkey", "repository_targets", type_="primary")
    op.create_primary_key("repository_targets_pkey", "repository_targets", ["workspace_id", "id"])
    for name, table in (("fk_scan_jobs_target", "scan_jobs"), ("fk_findings_target", "findings")):
        op.create_foreign_key(
            name, table, "repository_targets", ["workspace_id", "target_id"], ["workspace_id", "id"]
        )
    op.drop_constraint("detection_rules_pkey", "detection_rules", type_="primary")
    op.create_primary_key("detection_rules_pkey", "detection_rules", ["workspace_id", "id"])
    op.drop_constraint("governance_policies_name_key", "governance_policies", type_="unique")
    op.create_unique_constraint(
        "uq_governance_policies_workspace_name", "governance_policies", ["workspace_id", "name"]
    )
    op.drop_index(op.f("ix_secrets_fingerprint"), table_name="secrets")
    op.create_index(op.f("ix_secrets_fingerprint"), "secrets", ["fingerprint"], unique=False)
    op.create_unique_constraint(
        "uq_secrets_workspace_fingerprint", "secrets", ["workspace_id", "fingerprint"]
    )

    op.create_table(
        "workspace_invites",
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_workspace_invites_workspace_id"),
        "workspace_invites",
        ["workspace_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema. Every account sees all data again."""
    # Being the admin of one's own workspace must not become being the admin of everything.
    op.execute(
        "UPDATE users SET role = 'viewer' WHERE workspace_id NOT IN "
        "(SELECT id FROM workspaces WHERE server_access)"
    )
    op.drop_table("workspace_invites")

    op.drop_constraint("uq_secrets_workspace_fingerprint", "secrets", type_="unique")
    op.drop_index(op.f("ix_secrets_fingerprint"), table_name="secrets")
    op.create_index(op.f("ix_secrets_fingerprint"), "secrets", ["fingerprint"], unique=True)
    op.drop_constraint(
        "uq_governance_policies_workspace_name", "governance_policies", type_="unique"
    )
    op.create_unique_constraint("governance_policies_name_key", "governance_policies", ["name"])
    op.drop_constraint("detection_rules_pkey", "detection_rules", type_="primary")
    op.create_primary_key("detection_rules_pkey", "detection_rules", ["id"])
    op.drop_constraint("fk_findings_target", "findings", type_="foreignkey")
    op.drop_constraint("fk_scan_jobs_target", "scan_jobs", type_="foreignkey")
    op.drop_constraint("repository_targets_pkey", "repository_targets", type_="primary")
    op.create_primary_key("repository_targets_pkey", "repository_targets", ["id"])
    op.create_foreign_key(
        "fk_findings_target_id_repository_targets",
        "findings",
        "repository_targets",
        ["target_id"],
        ["id"],
    )
    op.create_foreign_key(
        "scan_jobs_target_id_fkey", "scan_jobs", "repository_targets", ["target_id"], ["id"]
    )

    op.drop_index("uq_users_workspace_owner", table_name="users")
    op.drop_column("users", "is_owner")
    for table in ("users", *OWNED):
        if table not in KEYED_BY_WORKSPACE:
            op.drop_index(op.f(f"ix_{table}_workspace_id"), table_name=table)
        op.drop_constraint(f"{table}_workspace_id_fkey", table, type_="foreignkey")
        op.drop_column(table, "workspace_id")
    op.drop_index("uq_workspaces_server_access", table_name="workspaces")
    op.drop_table("workspaces")
