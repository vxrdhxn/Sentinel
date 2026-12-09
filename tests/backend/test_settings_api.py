"""Account settings (password change) and the admin view of server configuration."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.server_settings import describe_settings
from backend.app.auth.roles import Role
from backend.app.auth.security import verify_password
from backend.app.config import Settings, settings
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.user import User
from tests.auth_helpers import PASSWORD, bearer, create_user

PASSWORD_URL = "/api/v1/auth/me/password"
SETTINGS_URL = "/api/v1/settings"
NEW_PASSWORD = "a-brand-new-passphrase"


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
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def users(session_factory: sessionmaker[Session]) -> dict[Role, User]:
    with session_factory() as db:
        return {role: create_user(db, role) for role in Role}


def old_token(user: User) -> dict[str, str]:
    """A login token issued a minute ago, before any password change in the test."""
    issued = datetime.now(UTC) - timedelta(minutes=1)
    token = jwt.encode(
        {"sub": str(user.id), "iat": issued, "exp": issued + timedelta(hours=1)},
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def change(
    client: TestClient, headers: dict[str, str], current: str = PASSWORD, new: str = NEW_PASSWORD
):  # type: ignore[no-untyped-def]
    return client.post(
        PASSWORD_URL,
        json={"current_password": current, "new_password": new},
        headers=headers,
    )


# Password change


def test_change_password_returns_a_working_token_and_revokes_older_ones(
    client: TestClient, users: dict[Role, User], session_factory: sessionmaker[Session]
) -> None:
    viewer = users[Role.VIEWER]
    earlier = old_token(viewer)
    assert client.get("/api/v1/auth/me", headers=earlier).status_code == 200

    response = change(client, bearer(client, viewer.email))

    assert response.status_code == 200, response.text
    fresh = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=fresh).status_code == 200
    assert client.get("/api/v1/auth/me", headers=earlier).status_code == 401
    with session_factory() as db:
        stored = db.get(User, viewer.id)
        assert stored is not None
        assert verify_password(NEW_PASSWORD, stored.password_hash)
        assert stored.password_changed_at is not None

    # The new password signs in; the old one no longer does.
    login = client.post(
        "/api/v1/auth/login", json={"email": viewer.email, "password": NEW_PASSWORD}
    )
    assert login.status_code == 200
    login = client.post("/api/v1/auth/login", json={"email": viewer.email, "password": PASSWORD})
    assert login.status_code == 401


def test_wrong_current_password_is_refused_and_counts_as_a_failure(
    client: TestClient, users: dict[Role, User], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "login_max_failures_per_account", 2)
    headers = bearer(client, users[Role.ANALYST].email)

    for _ in range(2):
        response = change(client, headers, current="not-my-password")
        assert response.status_code == 400
        assert response.json()["detail"] == "Current password is incorrect"

    throttled = change(client, headers)
    assert throttled.status_code == 429
    assert "Retry-After" in throttled.headers


def test_new_password_must_differ_and_meet_the_length_rule(
    client: TestClient, users: dict[Role, User]
) -> None:
    headers = bearer(client, users[Role.VIEWER].email)

    assert change(client, headers, new=PASSWORD).status_code == 400
    short = change(client, headers, new="Qx7#zp")
    assert short.status_code == 422
    assert "Qx7#zp" not in short.text  # validation errors never echo the input


def test_password_change_needs_a_session_not_an_api_key(
    client: TestClient, users: dict[Role, User]
) -> None:
    headers = bearer(client, users[Role.VIEWER].email)
    key = client.post("/api/v1/api-keys", json={"name": "ci"}, headers=headers).json()["key"]

    response = change(client, {"Authorization": f"Bearer {key}"})

    assert response.status_code == 403
    assert change(client, {}).status_code == 401


def test_tokens_without_issued_at_are_refused_after_a_change(
    client: TestClient, users: dict[Role, User]
) -> None:
    viewer = users[Role.VIEWER]
    legacy = jwt.encode(
        {"sub": str(viewer.id), "exp": datetime.now(UTC) + timedelta(hours=1)},
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    headers = {"Authorization": f"Bearer {legacy}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    assert change(client, bearer(client, viewer.email)).status_code == 200

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


# Server settings


@pytest.mark.parametrize("role", [Role.VIEWER, Role.ANALYST])
def test_only_admins_see_server_settings(
    client: TestClient, users: dict[Role, User], role: Role
) -> None:
    assert client.get(SETTINGS_URL, headers=bearer(client, users[role].email)).status_code == 403
    assert client.get(SETTINGS_URL).status_code == 401


def test_admin_sees_grouped_settings(client: TestClient, users: dict[Role, User]) -> None:
    response = client.get(SETTINGS_URL, headers=bearer(client, users[Role.ADMIN].email))

    assert response.status_code == 200
    body = response.json()
    titles = [section["title"] for section in body["sections"]]
    assert titles[0] == "General"
    assert "Scans" in titles
    items = {item["name"]: item for section in body["sections"] for item in section["items"]}
    assert items["SELF_REGISTRATION_ENABLED"]["value"] is settings.self_registration_enabled
    assert items["SCAN_REMOTE_ALLOWED_HOSTS"]["value"] == [
        "github.com",
        "gitlab.com",
        "bitbucket.org",
    ]


def test_secrets_are_reported_only_as_set_or_not() -> None:
    config = Settings(
        _env_file=None,
        jwt_secret_key=SecretStr("x" * 40 + "jwt-value-that-must-not-leak"),
        metrics_token=SecretStr("metrics-token-that-must-not-leak"),
        scan_remote_token=None,
        database_url="postgresql+psycopg2://sentinel:db-password-that-must-not-leak@db:5432/sentinel",
    )

    described = describe_settings(config)

    dumped = described.model_dump_json()
    assert "must-not-leak" not in dumped
    items = {item.name: item for section in described.sections for item in section.items}
    assert items["JWT_SECRET_KEY"].secret is True
    assert items["JWT_SECRET_KEY"].value is True
    assert items["METRICS_TOKEN"].value is True
    assert items["SCAN_REMOTE_TOKEN"].value is False
    assert items["DATABASE_URL"].value == "postgresql+psycopg2://sentinel:***@db:5432/sentinel"


def test_development_jwt_secret_is_reported_as_not_set() -> None:
    items = {
        item.name: item
        for section in describe_settings(Settings(_env_file=None)).sections
        for item in section.items
    }
    assert items["JWT_SECRET_KEY"].value is False
