"""Roles and the permissions each one grants.

This is the single source of the permission matrix (documented in
``docs/implementation-notes/70-role-based-access-control.md``). Routes ask for a
permission, never for a role, so changing what a role may do is a change here only.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.app.models.user import User


class Role(StrEnum):
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


DEFAULT_ROLE = Role.VIEWER


class Permission(StrEnum):
    READ = "read"
    """View targets, scans, findings, finding events and the summary."""
    SCAN_START = "scans:start"
    FINDING_TRIAGE = "findings:triage"
    """Change a finding's status or owner and add remediation notes."""
    TARGET_MANAGE = "targets:manage"
    RULE_MANAGE = "rules:manage"
    """Add, change and remove custom detection rules (#136)."""
    USER_MANAGE = "users:manage"
    """Invite and remove teammates and change their roles. Only a team's owner has it."""
    WEBHOOK_MANAGE = "webhooks:manage"
    """Add, change, test and remove webhooks (#150)."""
    GOVERNANCE_MANAGE = "governance:manage"
    """Add, change and remove governance policies."""
    SETTINGS_READ = "settings:read"
    """View the server's effective configuration, with secrets withheld."""
    SERVER_USE = "server:use"
    """Use what belongs to whoever runs the server: its AWS and Kubernetes access, its
    folders, its private-repository token and its plugins."""


OWNER_ONLY = frozenset({Permission.USER_MANAGE})
SERVER_ONLY = frozenset({Permission.SETTINGS_READ, Permission.SERVER_USE})
"""No role grants these by itself: see ``permissions_for``."""


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: frozenset({Permission.READ}),
    Role.ANALYST: frozenset({Permission.READ, Permission.SCAN_START, Permission.FINDING_TRIAGE}),
    Role.ADMIN: frozenset(Permission) - OWNER_ONLY - SERVER_ONLY,
}


def permissions_for(user: User) -> frozenset[Permission]:
    """Everything ``user`` may do in their workspace: their role, plus managing people if
    they own a team, plus the server's own resources if their workspace has them."""
    try:
        role = Role(user.role)
    except ValueError:
        return frozenset()
    granted = ROLE_PERMISSIONS[role]
    if user.is_owner and user.workspace.is_team:
        granted |= OWNER_ONLY
    if role is Role.ADMIN and user.workspace.server_access:
        granted |= SERVER_ONLY
    return granted
