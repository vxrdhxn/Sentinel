"""Keeps each workspace's data apart.

A session works for one workspace (``set_workspace``). From then on every query on a
``WorkspaceOwned`` table only sees that workspace's rows, and new rows are stamped with it.
A query on such a table without a workspace raises ``WorkspaceScopeError``: forgetting the
workspace is an error, never a leak.

The few queries that must cover every workspace (metrics, recovering interrupted scans,
looking up an invitation) say so with ``.execution_options(**ALL_WORKSPACES)``.

Raw SQL in ``text()`` is not checked; do not use it on these tables.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import event, inspect
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria
from sqlalchemy.sql import visitors

from backend.app.models.base import Base
from backend.app.models.workspace import WorkspaceOwned

ALL_WORKSPACES: dict[str, Any] = {"sentinel_all_workspaces": True}
_KEY = "workspace_id"


class WorkspaceScopeError(RuntimeError):
    """A query or change would have crossed, or ignored, the workspace boundary."""


def set_workspace(session: Session, workspace_id: UUID) -> Session:
    """Limit ``session`` to one workspace. It cannot be moved to another one later."""
    current = session.info.get(_KEY)
    if current is not None and current != workspace_id:
        raise WorkspaceScopeError("the session already works for another workspace")
    session.info[_KEY] = workspace_id
    return session


def workspace_of(session: Session) -> UUID | None:
    return session.info.get(_KEY)


def workspace_sessions(factory: Callable[[], Session], workspace_id: UUID) -> Callable[[], Session]:
    """``factory``, with every session it opens limited to the workspace."""
    return lambda: set_workspace(factory(), workspace_id)


def owned_tables() -> frozenset[str]:
    return frozenset(
        mapper.local_table.name  # type: ignore[attr-defined]
        for mapper in Base.registry.mappers
        if issubclass(mapper.class_, WorkspaceOwned)
    )


def _tables(statement: Any) -> set[str]:
    """Names of every table the statement reads or writes, also inside subqueries."""
    names: set[str] = set()
    for element in visitors.iterate(statement):
        # A table, a column (which knows its table), or the target of an UPDATE/DELETE.
        for table in (element, getattr(element, "table", None)):
            if getattr(table, "__visit_name__", None) == "table":
                names.add(table.name)
    return names


@event.listens_for(Session, "do_orm_execute")
def _limit_query(state: ORMExecuteState) -> None:
    if state.is_column_load or state.is_relationship_load:
        # Reloading, or following a relationship of, a row this session already has.
        return
    if state.execution_options.get("sentinel_all_workspaces"):
        return
    touched = _tables(state.statement) & owned_tables()
    if not touched:
        return
    workspace_id = workspace_of(state.session)
    if workspace_id is None:
        raise WorkspaceScopeError(f"no workspace set for a query on {', '.join(sorted(touched))}")
    if state.is_insert or not state.is_orm_statement:
        # The filter below only applies to ORM queries: refuse rather than skip it.
        raise WorkspaceScopeError(f"cannot limit this statement on {', '.join(sorted(touched))}")
    state.statement = state.statement.options(
        with_loader_criteria(
            WorkspaceOwned,
            lambda cls: cls.workspace_id == workspace_id,
            include_aliases=True,
        )
    )


@event.listens_for(Session, "before_flush")
def _stamp_rows(session: Session, _context: object, _instances: object) -> None:
    workspace_id = workspace_of(session)
    for row in session.new:
        if not isinstance(row, WorkspaceOwned):
            continue
        if row.workspace_id is None:
            if workspace_id is None:
                raise WorkspaceScopeError(f"no workspace set for a new {type(row).__name__}")
            row.workspace_id = workspace_id
        elif workspace_id is not None and row.workspace_id != workspace_id:
            raise WorkspaceScopeError(f"a new {type(row).__name__} is for another workspace")
    for row in session.dirty:
        if not isinstance(row, WorkspaceOwned):
            continue
        # Not ``history.deleted``: the old value is unknown when it was not loaded.
        moved = inspect(row).attrs.workspace_id.history.added
        if moved and (workspace_id is None or row.workspace_id != workspace_id):
            raise WorkspaceScopeError(f"a {type(row).__name__} cannot change workspace")
