"""The guard that keeps workspaces apart (backend/app/workspaces/scope.py)."""

from collections.abc import Iterator
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, delete, func, insert, join, select, true, update
from sqlalchemy.orm import Session, aliased
from sqlalchemy.pool import StaticPool

from backend.app.models import Base, Webhook
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import FindingEvent, FindingEventType
from backend.app.models.secret import Secret, SecretType
from backend.app.workspaces.scope import (
    ALL_WORKSPACES,
    WorkspaceScopeError,
    owned_tables,
    set_workspace,
    workspace_sessions,
)
from tests.auth_helpers import make_workspace

pytestmark = pytest.mark.usefixtures("strict_workspaces")

A, B = uuid4(), uuid4()


@pytest.fixture
def engine() -> Iterator:  # type: ignore[type-arg]
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for workspace_id in (A, B):
            db.add(make_workspace(workspace_id, server_access=False))
        db.commit()
    for workspace_id in (A, B):
        with session(engine, workspace_id) as db:
            db.add(webhook(str(workspace_id)))
            secret = Secret(secret_type=SecretType.API_KEY, fingerprint="same")
            db.add(secret)
            db.flush()
            finding = Finding(
                secret_id=secret.id,
                source=FindingSource.GIT,
                repository=str(workspace_id),
                confidence=0.9,
                severity=Severity.HIGH,
                status=FindingStatus.DISCOVERED,
            )
            db.add(finding)
            db.flush()
            db.add(
                FindingEvent(
                    finding_id=finding.id, event_type=FindingEventType.NOTE_ADDED, actor="x"
                )
            )
            db.commit()
    yield engine
    engine.dispose()


def session(engine, workspace_id: UUID) -> Session:  # type: ignore[no-untyped-def]
    return workspace_sessions(lambda: Session(engine), workspace_id)()


def webhook(name: str, **values: object) -> Webhook:
    return Webhook(
        name=name, url="https://x.example", secret="s", events="scan.completed", **values
    )


def test_every_table_with_a_workspace_is_guarded() -> None:
    with_column = {
        table.name for table in Base.metadata.tables.values() if "workspace_id" in table.columns
    }

    # Accounts are looked up before a workspace is known; routes about them filter themselves.
    assert owned_tables() == with_column - {"users"}
    # A new table has to be added here, or belong to a workspace.
    assert set(Base.metadata.tables) - owned_tables() == {"users", "api_keys", "workspaces"}


@pytest.mark.parametrize("workspace_id", [A, B, A])
def test_every_kind_of_query_sees_one_workspace(engine, workspace_id) -> None:  # type: ignore[no-untyped-def]
    mine = str(workspace_id)
    other = aliased(Finding)
    with session(engine, workspace_id) as db:
        assert db.scalars(select(Webhook.name)).all() == [mine]
        assert [item.name for item in db.scalars(select(Webhook))] == [mine]
        assert db.scalar(select(func.count()).select_from(Webhook)) == 1
        assert db.scalars(select(other.repository)).all() == [mine]
        # In a subquery, a join, a relationship and a derived table.
        secrets = select(Secret.id).where(Secret.fingerprint == "same")
        assert db.scalars(select(Finding.repository).where(Finding.secret_id.in_(secrets))).all()
        derived = join(secrets.subquery("s"), Finding, true())
        assert db.scalar(select(func.count(Finding.id)).select_from(derived)) == 1
        joined = select(Finding.repository).join(
            FindingEvent, FindingEvent.finding_id == Finding.id
        )
        assert db.scalars(joined).all() == [mine]
        pairs = select(Finding.repository, other.repository).join(other, true())
        assert db.execute(pairs).all() == [(mine, mine)]
        assert db.scalars(select(Finding)).one().secret.workspace_id == workspace_id
        assert [item.name for item in db.query(Webhook)] == [mine]


def test_a_subquery_alone_is_limited(engine) -> None:  # type: ignore[no-untyped-def]
    """An outer row of ours must not match through another workspace's rows."""
    with session(engine, B) as db:
        db.execute(delete(FindingEvent))
        db.execute(delete(Finding))
        db.commit()
    with session(engine, B) as db:
        findings = select(Finding.id).where(Finding.severity == "high").exists()
        assert db.scalars(select(Webhook.name).where(findings)).all() == []
        assert (
            db.scalars(
                select(Webhook.name).where(select(func.count(Finding.id)).scalar_subquery() > 0)
            ).all()
            == []
        )


def test_another_workspaces_row_cannot_be_loaded_by_id(engine) -> None:  # type: ignore[no-untyped-def]
    with session(engine, A) as db:
        theirs = db.scalars(select(Webhook.id)).one()

    with session(engine, B) as db:
        assert db.get(Webhook, theirs) is None
        assert db.get(Webhook, theirs, with_for_update=True) is None


def test_updates_and_deletes_stay_inside(engine) -> None:  # type: ignore[no-untyped-def]
    with session(engine, A) as db:
        db.execute(update(Webhook).values(url="https://changed.example"))
        db.execute(delete(FindingEvent))
        db.commit()

    with session(engine, B) as db:
        assert db.scalars(select(Webhook.url)).all() == ["https://x.example"]
        assert db.scalar(select(func.count()).select_from(FindingEvent)) == 1


@pytest.mark.parametrize(
    "statement",
    [
        select(Webhook),
        select(func.count()).select_from(Webhook),
        select(func.count()).select_from(select(Webhook).subquery()),
        select(Webhook.__table__),
        update(Webhook).values(name="x"),
        delete(Webhook),
        insert(Webhook).values(name="x"),
    ],
)
def test_without_a_workspace_nothing_runs(engine, statement) -> None:  # type: ignore[no-untyped-def]
    with Session(engine) as db, pytest.raises(WorkspaceScopeError):
        db.execute(statement)


@pytest.mark.parametrize(
    "statement",
    [
        select(Webhook.__table__),
        select(func.count()).select_from(select(Webhook.__table__).subquery()),
        update(Webhook.__table__).values(name="x"),
        insert(Webhook).values(name="x"),
    ],
)
def test_statements_the_filter_cannot_reach_are_refused(engine, statement) -> None:  # type: ignore[no-untyped-def]
    with session(engine, A) as db, pytest.raises(WorkspaceScopeError):
        db.execute(statement)


def test_a_query_can_ask_for_every_workspace(engine) -> None:  # type: ignore[no-untyped-def]
    with Session(engine) as db:
        assert len(db.scalars(select(Webhook).execution_options(**ALL_WORKSPACES)).all()) == 2


def test_new_rows_belong_to_the_sessions_workspace(engine) -> None:  # type: ignore[no-untyped-def]
    with session(engine, A) as db:
        row = webhook("new")
        db.add(row)
        db.commit()
        assert row.workspace_id == A

        db.add(webhook("theirs", workspace_id=B))
        with pytest.raises(WorkspaceScopeError):
            db.commit()
        db.rollback()

        row.workspace_id = B
        with pytest.raises(WorkspaceScopeError):
            db.commit()

    with Session(engine) as db:
        db.add(webhook("nobody's"))
        with pytest.raises(WorkspaceScopeError):
            db.commit()


def test_a_session_cannot_move_to_another_workspace(engine) -> None:  # type: ignore[no-untyped-def]
    with session(engine, A) as db:
        set_workspace(db, A)
        with pytest.raises(WorkspaceScopeError):
            set_workspace(db, B)
