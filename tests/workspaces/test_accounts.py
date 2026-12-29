"""Signing up, logging in, inviting and removing people."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.invites import MAX_INVITES
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base
from backend.app.models.workspace import WorkspaceInvite
from backend.app.workspaces.scope import ALL_WORKSPACES
from tests.auth_helpers import PASSWORD, bearer

pytestmark = pytest.mark.usefixtures("strict_workspaces")

V1 = "/api/v1"
OWNER = "owner@example.com"
MATE = "mate@example.com"


@pytest.fixture
def factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine)
    finally:
        engine.dispose()


@pytest.fixture
def client(factory) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    def override() -> Iterator[Session]:
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def sign_up(client: TestClient, email: str, team: str | None = None):  # type: ignore[no-untyped-def]
    body = {"email": email, "password": PASSWORD}
    if team is not None:
        body |= {"account_type": "team", "team_name": team}
    return client.post(f"{V1}/auth/register", json=body)


def invite(client: TestClient, headers: dict, email: str = MATE, role: str = "analyst"):  # type: ignore[no-untyped-def]
    return client.post(f"{V1}/invites", json={"email": email, "role": role}, headers=headers)


def accept(client: TestClient, token: str):  # type: ignore[no-untyped-def]
    return client.post(f"{V1}/auth/invites/accept", json={"token": token, "password": PASSWORD})


@pytest.fixture
def owner(client: TestClient) -> dict[str, str]:
    assert sign_up(client, OWNER, "Platform").status_code == 201
    return bearer(client, OWNER)


# --- signing up and logging in --------------------------------------------------------


def test_personal_and_team_sign_up(client: TestClient) -> None:
    personal = sign_up(client, "me@example.com").json()
    team = sign_up(client, OWNER, "  Platform ").json()

    assert (personal["workspace"]["kind"], personal["role"]) == ("personal", "admin")
    assert (team["workspace"]["kind"], team["workspace"]["name"]) == ("team", "Platform")
    assert team["is_owner"] and team["role"] == "admin"
    assert personal["workspace"]["id"] != team["workspace"]["id"]
    assert not personal["workspace"]["server_access"] and not team["workspace"]["server_access"]


@pytest.mark.parametrize(
    "extra",
    [
        {"account_type": "team"},
        {"account_type": "team", "team_name": "   "},
        {"account_type": "team", "team_name": "x" * 101},
        {"account_type": "personal", "team_name": "Mine"},
        {"account_type": "company"},
        {"server_access": True},
        {"role": "admin"},
        {"workspace_id": "00000000-0000-4000-8000-000000000001"},
    ],
)
def test_sign_up_refuses_what_does_not_fit(client: TestClient, extra: dict) -> None:
    body = {"email": "me@example.com", "password": PASSWORD, **extra}

    assert client.post(f"{V1}/auth/register", json=body).status_code == 422


def test_login_says_which_kind_of_account_it_is(client: TestClient, owner: dict) -> None:
    def log_in(account_type: str, password: str = PASSWORD):  # type: ignore[no-untyped-def]
        body = {"email": OWNER, "password": password, "account_type": account_type}
        return client.post(f"{V1}/auth/login", json=body)

    assert log_in("team").status_code == 200
    wrong_kind = log_in("personal")
    assert wrong_kind.status_code == 409
    assert wrong_kind.json()["detail"] == "This is a team account. Choose Team to log in."
    # Without the password, the answer does not tell which kind it is.
    assert log_in("personal", "wrong-password").status_code == 401
    assert log_in("team", "wrong-password").status_code == 401


# --- invitations ----------------------------------------------------------------------


def test_an_invited_teammate_joins_with_the_chosen_role(client, owner, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # Works on a server where strangers cannot sign up.
    monkeypatch.setattr(settings, "self_registration_enabled", False)
    created = invite(client, owner)
    token = created.json()["token"]

    details = client.post(f"{V1}/auth/invites/lookup", json={"token": token})
    joined = accept(client, token)

    assert created.status_code == 201
    assert details.json() == {"team": "Platform", "email": MATE, "role": "analyst"}
    assert joined.status_code == 201
    assert (joined.json()["role"], joined.json()["is_owner"]) == ("analyst", False)
    members = client.get(f"{V1}/users", headers=owner).json()["items"]
    assert [item["email"] for item in members] == [MATE, OWNER]
    assert client.get(f"{V1}/invites", headers=owner).json()["items"] == []


def test_a_link_works_once(client: TestClient, owner: dict) -> None:
    token = invite(client, owner).json()["token"]

    assert accept(client, token).status_code == 201
    assert accept(client, token).status_code == 404


def test_expired_withdrawn_replaced_and_wrong_links_do_not_work(client, owner, factory) -> None:  # type: ignore[no-untyped-def]
    replaced = invite(client, owner).json()["token"]
    withdrawn = invite(client, owner).json()
    client.delete(f"{V1}/invites/{withdrawn['id']}", headers=owner)
    expired = invite(client, owner, "late@example.com").json()["token"]
    with factory() as db:
        db.execute(
            update(WorkspaceInvite)
            .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            .execution_options(**ALL_WORKSPACES)
        )
        db.commit()

    for token in (replaced, withdrawn["token"], expired, "wrong"):
        assert client.post(f"{V1}/auth/invites/lookup", json={"token": token}).status_code == 404
        assert accept(client, token).status_code == 404
    assert client.get(f"{V1}/invites", headers=owner).json()["items"] == []


def test_the_token_is_stored_as_a_hash_and_shown_once(client, owner, factory) -> None:  # type: ignore[no-untyped-def]
    token = invite(client, owner).json()["token"]

    listed = client.get(f"{V1}/invites", headers=owner)
    with factory() as db:
        stored = db.scalar(select(WorkspaceInvite).execution_options(**ALL_WORKSPACES))

    assert token not in listed.text
    assert token not in stored.token_hash


def test_an_email_with_an_account_cannot_be_invited_or_join(client, owner) -> None:  # type: ignore[no-untyped-def]
    token = invite(client, owner).json()["token"]
    sign_up(client, MATE)  # they sign up on their own before opening the link

    assert accept(client, token).status_code == 409
    assert invite(client, owner).status_code == 409


def test_open_invitations_are_limited(client, owner, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    assert MAX_INVITES == 50
    monkeypatch.setattr("backend.app.api.v1.invites.MAX_INVITES", 1)

    assert invite(client, owner).status_code == 201
    assert invite(client, owner, "third@example.com").status_code == 409
    assert invite(client, owner).status_code == 201  # replaces the first


# --- managing people ------------------------------------------------------------------


@pytest.mark.parametrize("role", ["admin", "analyst", "viewer"])
def test_only_the_owner_manages_people(client, owner, role) -> None:  # type: ignore[no-untyped-def]
    mate_id = accept(client, invite(client, owner, role=role).json()["token"]).json()["id"]
    mate = bearer(client, MATE)

    assert client.get(f"{V1}/users", headers=mate).status_code == 403
    assert invite(client, mate, "x@example.com").status_code == 403
    change = {"role": "admin"}
    assert client.patch(f"{V1}/users/{mate_id}/role", json=change, headers=mate).status_code == 403
    assert client.delete(f"{V1}/users/{mate_id}", headers=mate).status_code == 403


def test_a_personal_account_has_nobody_to_manage(client: TestClient) -> None:
    sign_up(client, "me@example.com")
    me = bearer(client, "me@example.com")

    assert client.get(f"{V1}/users", headers=me).status_code == 403
    assert invite(client, me).status_code == 403


def test_a_removed_teammate_loses_access_at_once(client, owner) -> None:  # type: ignore[no-untyped-def]
    mate_id = accept(client, invite(client, owner).json()["token"]).json()["id"]
    mate = bearer(client, MATE)
    key = client.post(f"{V1}/api-keys", json={"name": "ci"}, headers=mate).json()["key"]
    assert client.get(f"{V1}/auth/me", headers=mate).status_code == 200

    assert client.delete(f"{V1}/users/{mate_id}", headers=owner).status_code == 204

    assert client.get(f"{V1}/auth/me", headers=mate).status_code == 401
    assert (
        client.get(f"{V1}/auth/me", headers={"Authorization": f"Bearer {key}"}).status_code == 401
    )
    assert sign_up(client, MATE).status_code == 201  # the email is free again


def test_the_owner_cannot_be_demoted_or_removed(client, owner) -> None:  # type: ignore[no-untyped-def]
    me = client.get(f"{V1}/auth/me", headers=owner).json()["id"]

    demote = client.patch(f"{V1}/users/{me}/role", json={"role": "viewer"}, headers=owner)

    assert demote.status_code == 409
    assert client.delete(f"{V1}/users/{me}", headers=owner).status_code == 409


# --- the server's own access ----------------------------------------------------------


@pytest.mark.parametrize(
    ("provider", "url"),
    [
        ("generic_git", "/etc"),
        ("generic_git", "file:///srv/repos"),
        ("kubernetes", "kubernetes://prod"),
        ("aws", "aws://default"),
    ],
)
def test_strangers_cannot_scan_with_the_servers_access(client, monkeypatch, provider, url) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "kubernetes_enabled", True)
    monkeypatch.setattr(settings, "aws_enabled", True)
    monkeypatch.setattr(settings, "scan_allowed_base_dirs", "/")
    sign_up(client, "me@example.com")
    me = bearer(client, "me@example.com")
    target = {"id": "t", "provider": provider, "url": url}
    remote = {"id": "ok", "provider": "github", "url": "https://github.com/x/y"}

    added = client.post(f"{V1}/targets", json=target, headers=me)
    assert client.post(f"{V1}/targets", json=remote, headers=me).status_code == 201
    changed = client.patch(f"{V1}/targets/ok", json={"provider": provider, "url": url}, headers=me)

    for response in (added, changed):
        assert response.status_code == 422
        assert "not available to your account" in response.text


def test_a_second_scan_waits_for_the_first(client, factory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("backend.app.api.v1.scans.SessionLocal", factory)
    # The first scan stays pending: its background run does nothing.
    monkeypatch.setattr("backend.app.scans.service.ScanService.execute_scan", lambda *_: None)
    for email in ("me@example.com", "you@example.com"):
        sign_up(client, email)
        headers = bearer(client, email)
        remote = {"id": "app", "provider": "github", "url": "https://github.com/x/y"}
        client.post(f"{V1}/targets", json=remote, headers=headers)

        first = client.post(f"{V1}/scans", json={"target_id": "app"}, headers=headers)
        second = client.post(f"{V1}/scans", json={"target_id": "app"}, headers=headers)

        # Someone else's unfinished scan does not count.
        assert (first.status_code, second.status_code) == (202, 429)
