"""Governance policies across sources, evaluated on PostgreSQL."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient

from backend.app import database
from backend.app.auth.dependencies import get_current_user
from backend.app.auth.roles import Role
from backend.app.main import app
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret, SecretType
from tests.auth_helpers import make_user

POLICIES = "/api/v1/governance/policies"
REPORT = "/api/v1/governance/report"
NOW = datetime.now(UTC)
_ids = count()


@pytest.fixture
def client(postgres_engine) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    app.dependency_overrides[get_current_user] = lambda: make_user(Role.ADMIN)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def as_role(role: Role) -> None:
    app.dependency_overrides[get_current_user] = lambda: make_user(role)


def add_finding(
    *,
    source: FindingSource = FindingSource.GIT,
    severity: Severity = Severity.HIGH,
    age_days: float = 0,
    status: FindingStatus = FindingStatus.DISCOVERED,
    owner: str | None = None,
    liveness: str | None = None,
    fingerprint: str | None = None,
    repository: str = "org/app",
) -> Finding:
    with database.SessionLocal() as db:
        secret = Secret(secret_type=SecretType.API_KEY, fingerprint=f"fp-{next(_ids)}")
        db.add(secret)
        db.flush()
        finding = Finding(
            secret_id=secret.id,
            source=source,
            repository=repository,
            file_path="config.py",
            confidence=0.9,
            severity=severity,
            status=status,
            owner=owner,
            liveness=liveness,
            value_fingerprint=fingerprint,
            created_at=NOW - timedelta(days=age_days),
        )
        db.add(finding)
        db.commit()
        db.refresh(finding)
        return finding


def create(client: TestClient, kind: str, **body: object) -> dict:
    response = client.post(POLICIES, json={"name": f"{kind}-{next(_ids)}", "kind": kind, **body})
    assert response.status_code == 201, response.text
    return response.json()


def report_for(client: TestClient, policy_id: str) -> dict:
    report = client.get(REPORT).json()
    return next(item for item in report["policies"] if item["policy"]["id"] == policy_id)


def test_remediation_sla_flags_old_open_findings_at_or_above_the_severity(
    client: TestClient,
) -> None:
    policy = create(client, "remediation_sla", params={"severity": "high", "days": 7})
    late = add_finding(severity=Severity.CRITICAL, age_days=10)
    add_finding(severity=Severity.HIGH, age_days=3)  # within the SLA
    add_finding(severity=Severity.MEDIUM, age_days=30)  # below the severity
    add_finding(severity=Severity.HIGH, age_days=30, status=FindingStatus.REMEDIATED)

    result = report_for(client, policy["id"])

    assert (
        policy["description"] == "Open findings of high severity or above are fixed within 7 days."
    )
    assert (result["compliant"], result["in_scope"], result["violations"]) == (False, 3, 1)
    assert [item["id"] for item in result["sample"]] == [str(late.id)]


def test_ownership_required(client: TestClient) -> None:
    policy = create(client, "ownership_required", params={"days": 2})
    add_finding(age_days=5)
    add_finding(age_days=5, owner="team-a")
    add_finding(age_days=1)

    assert report_for(client, policy["id"])["violations"] == 1


def test_no_active_credentials(client: TestClient) -> None:
    policy = create(client, "no_active_credentials")
    add_finding(liveness="active")
    add_finding(liveness="inactive")

    assert report_for(client, policy["id"])["violations"] == 1


def test_reuse_across_sources_links_a_cluster_secret_to_a_git_leak(client: TestClient) -> None:
    policy = create(client, "no_reused_credentials", params={"across": "sources"})
    add_finding(source=FindingSource.GIT, fingerprint="shared")
    add_finding(source=FindingSource.KUBERNETES, fingerprint="shared", repository="prod")
    add_finding(source=FindingSource.GIT, fingerprint="git-only", repository="a")
    add_finding(source=FindingSource.GIT, fingerprint="git-only", repository="b")

    result = report_for(client, policy["id"])

    assert result["violations"] == 2
    assert {item["source"]: item["violations"] for item in result["by_source"]} == {
        "git": 1,
        "kubernetes": 1,
    }

    across_targets = create(client, "no_reused_credentials", params={"across": "targets"})
    assert report_for(client, across_targets["id"])["violations"] == 4


def test_a_policy_can_be_limited_to_sources(client: TestClient) -> None:
    policy = create(client, "no_active_credentials", sources=["kubernetes"])
    add_finding(source=FindingSource.GIT, liveness="active")
    add_finding(source=FindingSource.KUBERNETES, liveness="active")

    result = report_for(client, policy["id"])

    assert (result["in_scope"], result["violations"]) == (1, 1)
    assert [item["source"] for item in result["by_source"]] == ["kubernetes"]


def test_recommended_policies_are_added_once(client: TestClient) -> None:
    first = client.post(f"{POLICIES}/recommended").json()["items"]
    second = client.post(f"{POLICIES}/recommended").json()["items"]

    assert len(first) == 5
    assert second == []
    report = client.get(REPORT).json()
    assert report["policy_count"] == 5
    assert report["compliant_count"] == 5  # no findings yet


def test_disabled_policies_are_left_out_of_the_report(client: TestClient) -> None:
    policy = create(client, "no_active_credentials")

    response = client.patch(f"{POLICIES}/{policy['id']}", json={"enabled": False})

    assert response.json()["enabled"] is False
    assert client.get(REPORT).json()["policy_count"] == 0


def test_params_are_validated_for_the_kind(client: TestClient) -> None:
    response = client.post(
        POLICIES,
        json={"name": "bad", "kind": "remediation_sla", "params": {"days": 0, "extra": 1}},
    )

    assert response.status_code == 422
    fields = {tuple(error["loc"]) for error in response.json()["detail"]}
    assert ("body", "params", "days") in fields
    assert ("body", "params", "extra") in fields


def test_names_are_unique(client: TestClient) -> None:
    client.post(POLICIES, json={"name": "One", "kind": "no_active_credentials"})

    response = client.post(POLICIES, json={"name": "One", "kind": "no_active_credentials"})

    assert response.status_code == 409


def test_viewers_read_the_report_but_only_admins_manage_policies(client: TestClient) -> None:
    policy = create(client, "no_active_credentials")
    as_role(Role.VIEWER)

    assert client.get(REPORT).status_code == 200
    assert client.get(POLICIES).status_code == 200
    assert (
        client.post(POLICIES, json={"name": "x", "kind": "no_active_credentials"}).status_code
        == 403
    )
    assert client.delete(f"{POLICIES}/{policy['id']}").status_code == 403


def test_delete(client: TestClient) -> None:
    policy = create(client, "no_active_credentials")

    assert client.delete(f"{POLICIES}/{policy['id']}").status_code == 204
    assert client.delete(f"{POLICIES}/{policy['id']}").status_code == 404
