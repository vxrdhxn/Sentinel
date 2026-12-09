"""Context analysis in the findings API: context fields and related findings."""

from datetime import UTC, datetime
from itertools import count

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret, SecretType

pytestmark = pytest.mark.usefixtures("admin_user")

client = TestClient(app)
_ids = count()


@pytest.fixture
def db_session(postgres_engine):
    session = Session(postgres_engine)
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def make_finding(db: Session, *, repository: str = "org/repo", **context: object) -> Finding:
    secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{next(_ids)}")
    db.add(secret)
    db.flush()
    finding = Finding(
        secret_id=secret.id,
        source=FindingSource.GIT,
        repository=repository,
        file_path="config/settings.py",
        confidence=0.9,
        severity=Severity.HIGH,
        status=FindingStatus.DISCOVERED,
        **context,
    )
    db.add(finding)
    db.commit()
    return finding


def test_finding_includes_its_context_but_not_the_value_fingerprint(db_session: Session) -> None:
    finding = make_finding(
        db_session,
        file_context="configuration",
        in_current_tree=False,
        commit_sha="abc123",
        commit_author="Dev One",
        committed_at=datetime(2026, 1, 2, tzinfo=UTC),
        value_fingerprint="a" * 64,
    )

    body = client.get(f"/api/v1/findings/{finding.id}").json()

    assert body["file_context"] == "configuration"
    assert body["in_current_tree"] is False
    assert body["commit_sha"] == "abc123"
    assert body["commit_author"] == "Dev One"
    assert body["committed_at"].startswith("2026-01-02")
    assert "value_fingerprint" not in body
    assert "a" * 64 not in str(body)


def test_findings_before_context_analysis_have_null_context(db_session: Session) -> None:
    body = client.get(f"/api/v1/findings/{make_finding(db_session).id}").json()

    assert body["file_context"] is None
    assert body["commit_sha"] is None


def test_related_lists_other_findings_of_the_same_value(db_session: Session) -> None:
    finding = make_finding(db_session, value_fingerprint="b" * 64)
    elsewhere = make_finding(db_session, repository="org/other", value_fingerprint="b" * 64)
    make_finding(db_session, value_fingerprint="c" * 64)

    response = client.get(f"/api/v1/findings/{finding.id}/related")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [str(elsewhere.id)]
    assert body["items"][0]["repository"] == "org/other"


def test_related_counts_beyond_the_limit(db_session: Session) -> None:
    finding = make_finding(db_session, value_fingerprint="d" * 64)
    for _ in range(3):
        make_finding(db_session, value_fingerprint="d" * 64)

    body = client.get(f"/api/v1/findings/{finding.id}/related?limit=2").json()

    assert len(body["items"]) == 2
    assert body["total"] == 3


def test_no_fingerprint_no_related_findings(db_session: Session) -> None:
    make_finding(db_session)
    finding = make_finding(db_session)

    assert client.get(f"/api/v1/findings/{finding.id}/related").json() == {
        "items": [],
        "total": 0,
    }


def test_related_of_a_missing_finding_is_404(db_session: Session) -> None:
    response = client.get("/api/v1/findings/00000000-0000-0000-0000-000000000000/related")
    assert response.status_code == 404
