"""Roles and the permissions each one grants.

This is the single source of the permission matrix (documented in
``docs/implementation-notes/70-role-based-access-control.md``). Routes ask for a
permission, never for a role, so changing what a role may do is a change here only.
"""

from __future__ import annotations

from enum import StrEnum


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
    WEBHOOK_MANAGE = "webhooks:manage"
    """Add, change, test and remove webhooks (#150)."""
    GOVERNANCE_MANAGE = "governance:manage"
    """Add, change and remove governance policies."""
    SETTINGS_READ = "settings:read"
    """View the server's effective configuration, with secrets withheld."""


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: frozenset({Permission.READ}),
    Role.ANALYST: frozenset({Permission.READ, Permission.SCAN_START, Permission.FINDING_TRIAGE}),
    Role.ADMIN: frozenset(Permission),
}


def has_permission(role: str, permission: Permission) -> bool:
    """Whether ``role`` grants ``permission``. Unknown roles grant nothing."""
    try:
        return permission in ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return False
