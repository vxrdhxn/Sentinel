from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.targets.models import RepositoryTarget
from backend.app.targets.postgres_store import PostgresTargetStore
from backend.app.targets.store import TargetAlreadyExistsError, TargetNotFoundError


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    RepositoryTargetRecord.__table__.create(engine)

    factory = sessionmaker(bind=engine, expire_on_commit=False)

    yield factory

    engine.dispose()


def make_target(target_id: str = "repo-a") -> RepositoryTarget:
    return RepositoryTarget(
        id=target_id,
        provider="github",
        url=f"https://github.com/org/{target_id}.git",
        default_branch="main",
    )


def test_add_and_get_target(
    session_factory: sessionmaker[Session],
) -> None:
    target = make_target()

    with session_factory() as db:
        store = PostgresTargetStore(db)
        store.add(target)

    with session_factory() as db:
        store = PostgresTargetStore(db)
        assert store.get("repo-a") == target


def test_list_targets_in_sorted_order(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as db:
        store = PostgresTargetStore(db)
        store.add(make_target("repo-c"))
        store.add(make_target("repo-a"))
        store.add(make_target("repo-b"))

    with session_factory() as db:
        store = PostgresTargetStore(db)
        assert [target.id for target in store.list()] == [
            "repo-a",
            "repo-b",
            "repo-c",
        ]


def test_duplicate_target_raises_error(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as db:
        store = PostgresTargetStore(db)
        store.add(make_target())

        with pytest.raises(TargetAlreadyExistsError):
            store.add(make_target())


def test_get_missing_target_returns_none(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as db:
        store = PostgresTargetStore(db)

        assert store.get("missing") is None


def test_update_target(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db:
        PostgresTargetStore(db).add(make_target())
    updated = make_target().model_copy(
        update={"url": "https://gitlab.com/org/moved.git", "default_branch": None}
    )

    with session_factory() as db:
        PostgresTargetStore(db).update(updated)

    with session_factory() as db:
        assert PostgresTargetStore(db).get("repo-a") == updated


def test_update_missing_target_raises(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db, pytest.raises(TargetNotFoundError):
        PostgresTargetStore(db).update(make_target())
