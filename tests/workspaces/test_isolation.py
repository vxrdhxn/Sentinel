"""Two teams with the same data call every endpoint; neither may see or change the other's.

``CALLS`` must cover every route of the API. A new route fails
``test_every_route_is_covered`` until it is added here and so shown to keep teams apart.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import database
from backend.app.accounts import new_member, new_owner
from backend.app.analysis.ai import ModelAnswer
from backend.app.api.v1.findings import get_ask
from backend.app.api.v1.invites import _hash
from backend.app.api.v1.webhooks import get_webhook_sender
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.main import app
from backend.app.models import Base
from backend.app.models.ai_analysis import FindingAIAnalysis
from backend.app.models.api_key import ApiKey
from backend.app.models.detection_rule import DetectionRuleRecord
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import FindingEvent, FindingEventType
from backend.app.models.governance_policy import GovernancePolicy
from backend.app.models.platform_check import PlatformCheck
from backend.app.models.repository_target import RepositoryTargetRecord
from backend.app.models.scan import ScanExecutionRecord, ScanJobRecord
from backend.app.models.secret import Secret, SecretType
from backend.app.models.webhook import Webhook
from backend.app.models.workspace import WorkspaceInvite, WorkspaceKind
from backend.app.scans.orchestrator import ScanOrchestrationResult, ScanOrchestrator
from backend.app.webhooks.delivery import DeliveryResult
from backend.app.workspaces.scope import ALL_WORKSPACES, owned_tables, set_workspace
from tests.auth_helpers import PASSWORD, bearer

pytestmark = pytest.mark.usefixtures("strict_workspaces")

V1 = "/api/v1"
ALICE, BOB = "alice", "bob"
"""Two team owners. Everything of a team's own contains its owner's name."""


class RecordingSender:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def send(self, url: str, secret: str, event: str, payload: dict) -> DeliveryResult:
        self.urls.append(url)
        return DeliveryResult(delivery_id="d", status_code=200, error=None)


@dataclass
class Team:
    name: str
    headers: dict[str, str]
    ids: dict[str, str]


def ask(prompt: str) -> ModelAnswer:
    answer = {
        "verdict": "likely_real",
        "priority": "high",
        "summary": "s",
        "reasoning": "r",
        "remediation_steps": ["rotate"],
    }
    return ModelAnswer(json.dumps(answer), "end_turn", "model", 1, 1)


def seed(name: str) -> dict[str, str]:
    """The same data for each team, down to the ids they choose and the secret found."""
    with database.SessionLocal() as db:
        owner = new_owner(db, f"{name}@example.com", PASSWORD, WorkspaceKind.TEAM, f"{name} team")
        mate = new_member(db, f"mate-of-{name}@example.com", PASSWORD, Role.VIEWER, owner.workspace)
        db.flush()
        set_workspace(db, owner.workspace_id)
        key = ApiKey(user_id=owner.id, name=f"{name} key", prefix="snt_x", key_hash=name)
        db.add_all(
            [
                key,
                RepositoryTargetRecord(
                    id="shared-app", provider="github", url=f"https://github.com/{name}/app"
                ),
                DetectionRuleRecord(id="shared-rule", description=f"{name} rule", regex="x{8}"),
            ]
        )
        db.flush()
        scan = ScanJobRecord(
            id=uuid4(), target_id="shared-app", status="completed", created_at=datetime.now(UTC)
        )
        scan.execution = ScanExecutionRecord(id=uuid4(), status="completed", error=f"{name} note")
        secret = Secret(secret_type=SecretType.API_KEY, fingerprint="same-fingerprint")
        db.add_all([scan, secret])
        db.flush()
        finding = Finding(
            secret_id=secret.id,
            target_id="shared-app",
            last_scan_id=scan.id,
            source=FindingSource.GIT,
            repository=f"{name}/app",
            file_path="config.py",
            line_number=1,
            confidence=0.9,
            severity=Severity.HIGH,
            status=FindingStatus.DISCOVERED,
            owner=name,
            value_fingerprint="same-value",
        )
        policy = GovernancePolicy(name=f"{name} policy", kind="no_active_credentials", params={})
        reuse = GovernancePolicy(
            name="Reuse", kind="no_reused_credentials", params={"across": "targets"}
        )
        webhook = Webhook(
            name=f"{name} hook",
            url=f"https://{name}.example.com/hook",
            secret=name,
            events="scan.completed,scan.failed",
        )
        invite = WorkspaceInvite(
            email=f"invited-by-{name}@example.com",
            role="viewer",
            token_hash=_hash(f"token-{name}"),
            expires_at=datetime.now(UTC) + timedelta(days=1),
        )
        db.add_all([finding, policy, reuse, webhook, invite])
        db.flush()
        db.add_all(
            [
                FindingEvent(
                    finding_id=finding.id,
                    event_type=FindingEventType.NOTE_ADDED,
                    actor=owner.email,
                    comment=f"{name} note",
                ),
                FindingAIAnalysis(
                    finding_id=finding.id,
                    model="m",
                    verdict="uncertain",
                    priority="low",
                    summary=f"{name} summary",
                    reasoning="r",
                    remediation_steps=[],
                    requested_by=owner.email,
                ),
                PlatformCheck(
                    scan_id=scan.id,
                    platform="github",
                    repository=f"{name}/app",
                    status_path=f"{name}/app",
                    branch="main",
                    commit_sha="0" * 40,
                    state="success",
                ),
            ]
        )
        db.commit()
        return {
            "finding_id": str(finding.id),
            "scan_id": str(scan.id),
            "policy_id": str(policy.id),
            "webhook_id": str(webhook.id),
            "invite_id": str(invite.id),
            "user_id": str(mate.id),
            "key_id": str(key.id),
            "target_id": "shared-app",
            "rule_id": "shared-rule",
        }


@pytest.fixture
def sender(monkeypatch: pytest.MonkeyPatch) -> RecordingSender:
    sender = RecordingSender()
    monkeypatch.setattr("backend.app.webhooks.notifier.default_sender", lambda: sender)
    return sender


@pytest.fixture
def client(postgres_engine, sender, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "ai_analysis_enabled", True)

    def nothing_found(self, target, configuration, **_) -> ScanOrchestrationResult:  # type: ignore[no-untyped-def]
        assert self._server_access is False
        return ScanOrchestrationResult(target_id=target.id)

    monkeypatch.setattr(ScanOrchestrator, "run_configured", nothing_found)
    app.dependency_overrides[get_ask] = lambda: ask
    app.dependency_overrides[get_webhook_sender] = lambda: sender
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def teams(client: TestClient) -> dict[str, Team]:
    ids = {name: seed(name) for name in (ALICE, BOB)}
    return {
        name: Team(name, bearer(client, f"{name}@example.com"), ids[name]) for name in (ALICE, BOB)
    }


RULE = {"id": "new-rule", "description": "d", "regex": "y{8}"}
TARGET = {"id": "new-app", "provider": "github", "url": "https://github.com/x/y"}
HOOK = {"name": "n", "url": "https://new.example.com/", "events": ["scan.completed"]}
POLICY = {"name": "new", "kind": "no_active_credentials"}

# Every route that works on a workspace's data, with a body it accepts.
CALLS: list[tuple[str, str, dict | None]] = [
    ("GET", "/api-keys", None),
    ("POST", "/api-keys", {"name": "new"}),
    ("DELETE", "/api-keys/{key_id}", None),
    ("GET", "/auth/me", None),
    ("GET", "/findings", None),
    ("GET", "/findings/export", None),
    ("GET", "/findings/summary", None),
    ("GET", "/findings/trends", None),
    ("GET", "/findings/{finding_id}", None),
    ("GET", "/findings/{finding_id}/related", None),
    ("GET", "/findings/{finding_id}/remediation", None),
    ("PATCH", "/findings/{finding_id}/status", {"status": "confirmed"}),
    ("PATCH", "/findings/{finding_id}/owner", {"owner": "someone"}),
    ("POST", "/findings/{finding_id}/notes", {"note": "n"}),
    ("GET", "/findings/{finding_id}/events", None),
    ("GET", "/findings/ai-analysis/status", None),
    ("GET", "/findings/{finding_id}/ai-analysis", None),
    ("POST", "/findings/{finding_id}/ai-analysis", None),
    ("GET", "/governance/report", None),
    ("GET", "/governance/policies", None),
    ("POST", "/governance/policies", POLICY),
    ("POST", "/governance/policies/recommended", None),
    ("PATCH", "/governance/policies/{policy_id}", {"enabled": False}),
    ("DELETE", "/governance/policies/{policy_id}", None),
    ("GET", "/invites", None),
    ("POST", "/invites", {"email": "new@example.com"}),
    ("DELETE", "/invites/{invite_id}", None),
    ("GET", "/rules", None),
    ("POST", "/rules", RULE),
    ("GET", "/rules/{rule_id}", None),
    ("PATCH", "/rules/{rule_id}", {"description": "changed"}),
    ("DELETE", "/rules/{rule_id}", None),
    ("GET", "/scans", None),
    ("GET", "/scans/{scan_id}", None),
    ("GET", "/scans/{scan_id}/platform-check", None),
    ("POST", "/scans/{scan_id}/cancel", None),
    ("POST", "/scans", {"target_id": "shared-app"}),
    ("GET", "/targets", None),
    ("POST", "/targets", TARGET),
    ("GET", "/targets/{target_id}", None),
    ("PATCH", "/targets/{target_id}", {"default_branch": "dev"}),
    ("DELETE", "/targets/{target_id}", None),
    ("GET", "/users", None),
    ("PATCH", "/users/{user_id}/role", {"role": "admin"}),
    ("DELETE", "/users/{user_id}", None),
    ("GET", "/webhooks", None),
    ("POST", "/webhooks", HOOK),
    ("PATCH", "/webhooks/{webhook_id}", {"enabled": False}),
    ("POST", "/webhooks/{webhook_id}/test", None),
    ("DELETE", "/webhooks/{webhook_id}", None),
]
# Routes about the server itself: these teams may not use them at all.
SERVER_ONLY = {
    ("GET", "/kubernetes/contexts"),
    ("POST", "/kubernetes/targets/{target_id}/check"),
    ("GET", "/aws/profiles"),
    ("POST", "/aws/targets/{target_id}/check"),
    ("GET", "/plugins"),
    ("GET", "/settings"),
}
# Routes used without a workspace; tested in test_accounts.py, test_auth_api.py and
# test_platform_api.py.
NO_WORKSPACE = {
    ("GET", "/version"),
    ("GET", "/auth/options"),
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    ("POST", "/auth/me/password"),
    ("POST", "/auth/invites/lookup"),
    ("POST", "/auth/invites/accept"),
    ("POST", "/integrations/{platform}/events"),
}
# Ids a team chooses itself: both teams have one by this name.
OWN_NAMES = ("target_id", "rule_id")


def call(client: TestClient, team: Team, method: str, path: str, body: dict | None, ids: dict):  # type: ignore[no-untyped-def]
    return client.request(method, V1 + path.format(**ids), json=body, headers=team.headers)


def everything_of(name: str) -> dict[str, list[tuple]]:
    """Every stored row of the team, as the database has it."""
    rows: dict[str, list[tuple]] = {}
    with database.engine.connect() as connection:
        users = Base.metadata.tables["users"]
        workspace_id = connection.scalar(
            select(users.c.workspace_id).where(users.c.email == f"{name}@example.com")
        )
        for table_name in sorted(owned_tables() | {"users"}):
            table = Base.metadata.tables[table_name]
            query = select(table).where(table.c.workspace_id == workspace_id)
            rows[table_name] = [
                tuple(row) for row in connection.execute(query.order_by(*table.primary_key))
            ]
    return rows


def test_every_route_is_covered() -> None:
    routes = {
        (method.upper(), path.removeprefix(V1))
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if path.startswith(V1)
    }

    covered = {(method, path) for method, path, _ in CALLS} | SERVER_ONLY | NO_WORKSPACE
    assert routes == covered


@pytest.mark.parametrize(("me", "them"), [(ALICE, BOB), (BOB, ALICE)])
def test_no_endpoint_shows_or_changes_another_teams_data(client, teams, sender, me, them) -> None:  # type: ignore[no-untyped-def]
    """Every call, made once with the other team's ids and then with the caller's own."""
    before = everything_of(them)

    for method, path, body in CALLS:
        if "{" in path and not any(f"{{{name}}}" in path for name in OWN_NAMES):
            response = call(client, teams[me], method, path, body, teams[them].ids)
            assert response.status_code == 404, f"{method} {path}: {response.text}"
            assert them not in response.text, f"{method} {path}"

    for method, path, body in CALLS:
        response = call(client, teams[me], method, path, body, teams[me].ids)
        expected = (409,) if path.endswith("/cancel") else (200, 201, 202, 204)
        assert response.status_code in expected, f"{method} {path}: {response.text}"
        assert them not in response.text, f"{method} {path} shows {them}'s data"

    assert everything_of(them) == before
    # The scan above finished and a test event was sent: only to the caller's own webhook.
    assert sender.urls and all(them not in url for url in sender.urls)


def test_counts_only_cover_your_own_data(client, teams) -> None:  # type: ignore[no-untyped-def]
    mine = teams[ALICE]

    def get(path: str) -> dict:
        return client.get(V1 + path, headers=mine.headers).json()

    assert get("/findings")["total"] == 1
    assert get("/findings/summary")["total"] == 1
    assert get("/findings/summary")["by_target"] == [{"target_id": "shared-app", "count": 1}]
    assert get("/findings/trends")["days"][-1]["opened"] == 1
    assert get("/scans")["total"] == 1
    # The same secret value is in both teams' findings: neither learns about the other's.
    assert get(f"/findings/{mine.ids['finding_id']}/related")["total"] == 0
    assert all(item["compliant"] for item in get("/governance/report")["policies"])
    assert len(get("/users")["items"]) == 2


def test_the_server_itself_is_out_of_reach(client, teams) -> None:  # type: ignore[no-untyped-def]
    for method, path in SERVER_ONLY:
        response = call(client, teams[ALICE], method, path, None, teams[ALICE].ids)
        assert response.status_code == 403, f"{method} {path}"


def test_api_keys_reach_only_their_owners_workspace(client, teams) -> None:  # type: ignore[no-untyped-def]
    key = client.post(f"{V1}/api-keys", json={"name": "ci"}, headers=teams[ALICE].headers).json()
    headers = {"Authorization": f"Bearer {key['key']}"}

    findings = client.get(f"{V1}/findings", headers=headers)
    theirs = client.get(f"{V1}/findings/{teams[BOB].ids['finding_id']}", headers=headers)

    assert [item["repository"] for item in findings.json()["items"]] == ["alice/app"]
    assert theirs.status_code == 404


def test_a_scan_stores_its_findings_in_its_own_workspace(client, teams, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """The same secret in the same place of a target with the same name, in both teams."""
    from tests.targets.test_target_deletion import normalized_finding, risk_result

    def found(self, target, configuration, **_) -> ScanOrchestrationResult:  # type: ignore[no-untyped-def]
        return ScanOrchestrationResult(
            target_id=target.id,
            findings=[{"finding": normalized_finding("same/repo"), "risk": risk_result()}],
        )

    monkeypatch.setattr(ScanOrchestrator, "run_configured", found)
    for name in (ALICE, BOB):
        response = client.post(
            f"{V1}/scans", json={"target_id": "shared-app"}, headers=teams[name].headers
        )
        assert response.status_code == 202

    with Session(database.engine) as db:
        rows = db.execute(
            select(Finding.workspace_id, Secret.workspace_id)
            .join(Secret, Finding.secret_id == Secret.id)
            .where(Finding.repository == "same/repo")
            .execution_options(**ALL_WORKSPACES)
        ).all()
    assert len({row[0] for row in rows}) == 2
    assert all(finding == secret for finding, secret in rows)
