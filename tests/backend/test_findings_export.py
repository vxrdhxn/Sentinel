"""Findings CSV export (#148), on SQLite."""

import csv
import io
from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.findings import export
from backend.app.findings.export import safe_cell
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret, SecretType

EXPORT = "/api/v1/findings/export"
SAME_TIME = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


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
def client(session_factory, admin_user) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


def add_findings(session_factory, count: int, **fields) -> None:  # type: ignore[no-untyped-def]
    with session_factory() as db:
        for _ in range(count):
            secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{uuid4()}")
            db.add(secret)
            db.flush()
            values = {
                "source": FindingSource.GIT,
                "repository": "org/repo",
                "confidence": 0.9,
                "severity": Severity.HIGH,
                "status": FindingStatus.DISCOVERED,
                "created_at": SAME_TIME,
                "updated_at": SAME_TIME,
                **fields,
            }
            db.add(Finding(secret_id=secret.id, **values))
        db.commit()


def rows(response) -> list[dict[str, str]]:  # type: ignore[no-untyped-def]
    return list(csv.DictReader(io.StringIO(response.text)))


def test_export_is_a_csv_download(client: TestClient, session_factory) -> None:  # type: ignore[no-untyped-def]
    add_findings(session_factory, 1, file_path="config/.env", line_number=3, owner="payments")

    response = client.get(EXPORT)

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="sentinel-findings-'
    )
    assert response.headers["x-total-count"] == "1"
    assert response.headers["x-truncated"] == "false"
    assert response.headers["cache-control"] == "no-store"
    [row] = rows(response)
    assert list(row) == [name for name, _ in export.COLUMNS]
    assert row["severity"] == "high"
    assert row["status"] == "discovered"
    assert row["secret_type"] == "api_key"
    assert row["source"] == "git"
    assert row["file_path"] == "config/.env"
    assert row["line_number"] == "3"
    assert row["owner"] == "payments"
    assert row["risk_score"] == ""
    assert row["created_at"].startswith("2026-12-01T09:00:00")


def test_export_never_contains_fingerprints(client: TestClient, session_factory) -> None:  # type: ignore[no-untyped-def]
    add_findings(session_factory, 2)

    response = client.get(EXPORT)

    assert "fp-" not in response.text


def test_export_applies_the_list_filters(client: TestClient, session_factory) -> None:  # type: ignore[no-untyped-def]
    add_findings(session_factory, 2, severity=Severity.CRITICAL, repository="org/payments")
    add_findings(session_factory, 3, severity=Severity.LOW)

    critical = rows(client.get(EXPORT, params={"severity": "critical"}))
    searched = rows(client.get(EXPORT, params={"q": "PAYMENTS"}))

    assert [row["severity"] for row in critical] == ["critical", "critical"]
    assert {row["repository"] for row in searched} == {"org/payments"}
    assert client.get(EXPORT, params={"severity": "urgent"}).status_code == 422


def test_export_pages_through_every_finding_without_repeats(
    client: TestClient, session_factory, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    # Same created_at for all: only the id tie-breaker keeps pages from overlapping.
    monkeypatch.setattr(export, "PAGE_SIZE", 3)
    add_findings(session_factory, 10)

    exported = rows(client.get(EXPORT))

    assert len(exported) == 10
    assert len({row["id"] for row in exported}) == 10


def test_export_is_capped(client: TestClient, session_factory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("backend.app.api.v1.findings.MAX_EXPORT_ROWS", 4)
    monkeypatch.setattr(export, "PAGE_SIZE", 3)
    add_findings(session_factory, 6)

    response = client.get(EXPORT)

    assert len(rows(response)) == 4
    assert response.headers["x-total-count"] == "4"
    assert response.headers["x-truncated"] == "true"


def test_formula_like_values_are_neutralized(client: TestClient, session_factory) -> None:  # type: ignore[no-untyped-def]
    add_findings(
        session_factory,
        1,
        repository='=HYPERLINK("https://evil.example")',
        file_path="+cmd",
        owner="@team",
    )

    [row] = rows(client.get(EXPORT))

    assert row["repository"] == '\'=HYPERLINK("https://evil.example")'
    assert row["file_path"] == "'+cmd"
    assert row["owner"] == "'@team"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        ("org/repo", "org/repo"),
        ("=1+1", "'=1+1"),
        ("-2", "'-2"),
        ("\tx", "'\tx"),
        ("\rx", "'\rx"),
        ("a=b", "a=b"),
        (0.75, "0.75"),
        (SAME_TIME, "2026-12-01T09:00:00+00:00"),
    ],
)
def test_safe_cell(value: object, expected: str) -> None:
    assert safe_cell(value) == expected
