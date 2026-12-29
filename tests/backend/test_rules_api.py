"""Custom detection rules API (#136), against the PostgreSQL test database."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from backend.app.api.v1.scans import get_scanner_registry
from backend.app.database import get_db
from backend.app.main import app
from backend.app.scans.configuration import ScanConfiguration
from tests.auth_helpers import make_workspace

pytestmark = pytest.mark.usefixtures("admin_user")

RULE = {
    "id": "acme-api-token",
    "description": "ACME internal API token",
    "regex": "acme_live_[A-Za-z0-9]{24}",
    "keywords": ["acme_live_"],
}


@pytest.fixture
def session_factory(postgres_engine) -> sessionmaker[Session]:  # type: ignore[no-untyped-def]
    return sessionmaker(bind=postgres_engine, expire_on_commit=False)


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


def test_create_and_list_rules(client: TestClient) -> None:
    created = client.post("/api/v1/rules", json=RULE)

    assert created.status_code == 201
    body = created.json()
    assert body["id"] == "acme-api-token"
    assert body["enabled"] is True
    assert body["entropy"] is None
    assert created.headers["location"].endswith("/api/v1/rules/acme-api-token")
    assert [item["id"] for item in client.get("/api/v1/rules").json()["items"]] == [
        "acme-api-token"
    ]


def test_duplicate_rule_returns_409(client: TestClient) -> None:
    client.post("/api/v1/rules", json=RULE)

    assert client.post("/api/v1/rules", json=RULE).status_code == 409


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"regex": "(?=x)abc"}, "regex"),
        ({"regex": "[broken"}, "regex"),
        ({"regex": ".*"}, "regex"),
        ({"id": "Not Valid"}, "id"),
        ({"keywords": ["no spaces please"]}, "keywords"),
    ],
)
def test_invalid_rule_returns_422_on_the_field(
    client: TestClient, overrides: dict, field: str
) -> None:
    response = client.post("/api/v1/rules", json={**RULE, **overrides})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


def test_update_rule(client: TestClient) -> None:
    client.post("/api/v1/rules", json=RULE)

    response = client.patch("/api/v1/rules/acme-api-token", json={"enabled": False, "entropy": 3.2})

    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["entropy"] == 3.2
    assert response.json()["regex"] == RULE["regex"]
    cleared = client.patch("/api/v1/rules/acme-api-token", json={"entropy": None})
    assert cleared.json()["entropy"] is None


def test_invalid_update_keeps_the_rule(client: TestClient) -> None:
    client.post("/api/v1/rules", json=RULE)

    response = client.patch("/api/v1/rules/acme-api-token", json={"regex": r"(a)\1"})

    assert response.status_code == 422
    assert client.get("/api/v1/rules/acme-api-token").json()["regex"] == RULE["regex"]


def test_delete_rule(client: TestClient) -> None:
    client.post("/api/v1/rules", json=RULE)

    assert client.delete("/api/v1/rules/acme-api-token").status_code == 204
    assert client.get("/api/v1/rules/acme-api-token").status_code == 404
    assert client.delete("/api/v1/rules/acme-api-token").status_code == 404


def test_scans_use_only_enabled_rules(client: TestClient, session_factory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("backend.app.api.v1.scans.SessionLocal", session_factory)
    client.post("/api/v1/rules", json=RULE)
    client.post("/api/v1/rules", json={**RULE, "id": "off", "enabled": False})

    [selected] = get_scanner_registry(make_workspace()).select(ScanConfiguration(target_id="repo"))
    scanner = selected.scanner

    assert [rule.id for rule in scanner.custom_rules] == ["acme-api-token"]
