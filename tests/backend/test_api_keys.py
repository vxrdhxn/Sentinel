"""Personal API keys (#144), with real login tokens and keys."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.api_keys import MAX_KEYS_PER_USER
from backend.app.auth.api_keys import hash_api_key
from backend.app.auth.roles import Role
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models.api_key import ApiKey
from backend.app.models.base import Base
from backend.app.models.user import User
from tests.auth_helpers import bearer, create_user

KEYS = "/api/v1/api-keys"


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine, expire_on_commit=False)
    finally:
        engine.dispose()


@pytest.fixture
def client(session_factory) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def users(session_factory) -> dict[Role, User]:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        return {role: create_user(db, role) for role in Role}


def create_key(client: TestClient, email: str, **body) -> dict:  # type: ignore[no-untyped-def]
    response = client.post(KEYS, json={"name": "ci", **body}, headers=bearer(client, email))
    assert response.status_code == 201, response.text
    return response.json()


def key_header(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def test_created_key_is_shown_once_and_only_its_hash_is_stored(
    client: TestClient, users: dict[Role, User], session_factory
) -> None:  # type: ignore[no-untyped-def]
    created = create_key(client, users[Role.ANALYST].email)

    assert created["key"].startswith("snt_")
    assert len(created["key"]) > 40
    assert created["prefix"] == created["key"][:12]
    assert created["name"] == "ci"
    assert created["expires_at"] is None
    assert created["last_used_at"] is None

    listed = client.get(KEYS, headers=bearer(client, users[Role.ANALYST].email)).json()["items"]
    assert [item["id"] for item in listed] == [created["id"]]
    assert "key" not in listed[0]

    with session_factory() as db:
        record = db.scalar(select(ApiKey))
        assert record.key_hash == hash_api_key(created["key"])
        stored = [str(value) for value in vars(record).values()]
        assert created["key"] not in stored


def test_key_authenticates_as_its_owner(client: TestClient, users: dict[Role, User]) -> None:
    key = create_key(client, users[Role.ANALYST].email)["key"]

    me = client.get("/api/v1/auth/me", headers=key_header(key))

    assert me.status_code == 200
    assert me.json()["email"] == users[Role.ANALYST].email


def test_key_has_its_owners_permissions(client: TestClient, users: dict[Role, User]) -> None:
    viewer_key = create_key(client, users[Role.VIEWER].email)["key"]
    admin_key = create_key(client, users[Role.ADMIN].email)["key"]

    assert client.get("/api/v1/users", headers=key_header(viewer_key)).status_code == 403
    assert client.get("/api/v1/users", headers=key_header(admin_key)).status_code == 200


def test_key_follows_role_changes(
    client: TestClient, users: dict[Role, User], session_factory
) -> None:  # type: ignore[no-untyped-def]
    key = create_key(client, users[Role.ANALYST].email)["key"]
    with session_factory() as db:
        db.get(User, users[Role.ANALYST].id).role = Role.ADMIN.value
        db.commit()

    assert client.get("/api/v1/webhooks", headers=key_header(key)).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", KEYS), ("POST", KEYS), ("DELETE", f"{KEYS}/00000000-0000-0000-0000-000000000000")],
)
def test_a_key_cannot_manage_keys(
    client: TestClient, users: dict[Role, User], method: str, path: str
) -> None:
    key = create_key(client, users[Role.ADMIN].email)["key"]

    response = client.request(method, path, json={"name": "x"}, headers=key_header(key))

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", KEYS), ("POST", KEYS), ("DELETE", f"{KEYS}/00000000-0000-0000-0000-000000000000")],
)
def test_managing_keys_requires_authentication(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path, json={"name": "x"}).status_code == 401


def test_revoked_key_stops_working(client: TestClient, users: dict[Role, User]) -> None:
    email = users[Role.ANALYST].email
    created = create_key(client, email)

    revoked = client.delete(f"{KEYS}/{created['id']}", headers=bearer(client, email))

    assert revoked.status_code == 204
    assert client.get("/api/v1/auth/me", headers=key_header(created["key"])).status_code == 401
    assert client.get(KEYS, headers=bearer(client, email)).json()["items"] == []


def test_cannot_see_or_revoke_another_users_key(
    client: TestClient, users: dict[Role, User]
) -> None:
    created = create_key(client, users[Role.ANALYST].email)
    admin = bearer(client, users[Role.ADMIN].email)

    assert client.get(KEYS, headers=admin).json()["items"] == []
    assert client.delete(f"{KEYS}/{created['id']}", headers=admin).status_code == 404
    assert client.get("/api/v1/auth/me", headers=key_header(created["key"])).status_code == 200


def test_expired_key_is_rejected(
    client: TestClient, users: dict[Role, User], session_factory
) -> None:  # type: ignore[no-untyped-def]
    created = create_key(client, users[Role.ANALYST].email, expires_in_days=30)
    expires_at = datetime.fromisoformat(created["expires_at"]).replace(tzinfo=UTC)  # SQLite
    assert timedelta(days=29) < expires_at - datetime.now(UTC) <= timedelta(days=30)

    with session_factory() as db:
        db.scalar(select(ApiKey)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()

    assert client.get("/api/v1/auth/me", headers=key_header(created["key"])).status_code == 401


def test_deactivated_users_keys_are_rejected(
    client: TestClient, users: dict[Role, User], session_factory
) -> None:  # type: ignore[no-untyped-def]
    key = create_key(client, users[Role.ANALYST].email)["key"]
    with session_factory() as db:
        db.get(User, users[Role.ANALYST].id).is_active = False
        db.commit()

    assert client.get("/api/v1/auth/me", headers=key_header(key)).status_code == 401


def test_unknown_key_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers=key_header("snt_" + "a" * 43))

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_last_used_is_recorded_at_most_once_a_minute(
    client: TestClient, users: dict[Role, User], session_factory
) -> None:  # type: ignore[no-untyped-def]
    key = create_key(client, users[Role.ANALYST].email)["key"]

    client.get("/api/v1/auth/me", headers=key_header(key))
    with session_factory() as db:
        first = db.scalar(select(ApiKey)).last_used_at
    client.get("/api/v1/auth/me", headers=key_header(key))
    with session_factory() as db:
        second = db.scalar(select(ApiKey)).last_used_at

    assert first is not None
    assert second == first


@pytest.mark.parametrize(
    "body",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "ci", "expires_in_days": 0},
        {"name": "ci", "expires_in_days": 366},
        {"name": "ci", "scopes": ["read"]},
    ],
)
def test_invalid_create_request_returns_422(
    client: TestClient, users: dict[Role, User], body: dict
) -> None:
    response = client.post(KEYS, json=body, headers=bearer(client, users[Role.VIEWER].email))

    assert response.status_code == 422


def test_key_limit_per_user(client: TestClient, users: dict[Role, User]) -> None:
    headers = bearer(client, users[Role.VIEWER].email)
    for index in range(MAX_KEYS_PER_USER):
        assert client.post(KEYS, json={"name": f"k{index}"}, headers=headers).status_code == 201

    response = client.post(KEYS, json={"name": "one more"}, headers=headers)

    assert response.status_code == 409
    other = client.post(KEYS, json={"name": "ci"}, headers=bearer(client, users[Role.ADMIN].email))
    assert other.status_code == 201
