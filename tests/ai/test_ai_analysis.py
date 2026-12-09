"""AI-assisted analysis with a fake Claude: the paid API is never called in tests."""

import json
from collections.abc import Iterator
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from backend.app import database
from backend.app.analysis.ai import ClaudeAnswer
from backend.app.api.v1.findings import get_claude
from backend.app.auth.dependencies import get_current_user
from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.main import app
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret, SecretType
from tests.auth_helpers import make_user

ANSWER = {
    "verdict": "likely_real",
    "priority": "critical",
    "summary": "A live AWS key in production configuration.",
    "reasoning": "file_context is configuration and provider_accepts_credential is active.",
    "remediation_steps": ["Rotate the key in IAM", "Remove it from settings.py"],
}


class FakeClaude:
    def __init__(self, text: str | None = None, stop_reason: str = "end_turn") -> None:
        self.text = json.dumps(ANSWER) if text is None else text
        self.stop_reason = stop_reason
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> ClaudeAnswer:
        self.prompts.append(prompt)
        return ClaudeAnswer(self.text, self.stop_reason, "claude-opus-5-5", 812, 240)


@pytest.fixture
def claude() -> FakeClaude:
    return FakeClaude()


@pytest.fixture
def client(postgres_engine, claude, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "ai_analysis_enabled", True)
    app.dependency_overrides[get_claude] = lambda: claude
    app.dependency_overrides[get_current_user] = lambda: make_user(Role.ANALYST)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_claude, None)
        app.dependency_overrides.pop(get_current_user, None)


def finding(**extra: object) -> str:
    with database.SessionLocal() as db:
        secret = Secret(secret_type=SecretType.CLOUD_CREDENTIAL, fingerprint=f"fp-{datetime.now()}")
        db.add(secret)
        db.flush()
        row = Finding(
            secret_id=secret.id,
            source=FindingSource.GIT,
            repository="payments",
            file_path="config/settings.py",
            line_number=12,
            confidence=0.95,
            severity=Severity.CRITICAL,
            status=FindingStatus.DISCOVERED,
            owner="payments-team",
            liveness="active",
            file_context="configuration",
            commit_author="Jane Developer",
            **extra,
        )
        db.add(row)
        db.commit()
        return str(row.id)


def url(finding_id: str) -> str:
    return f"/api/v1/findings/{finding_id}/ai-analysis"


def test_an_analysis_is_stored_and_returned(client: TestClient, claude: FakeClaude) -> None:
    finding_id = finding()

    response = client.post(url(finding_id))

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["verdict"], body["priority"]) == ("likely_real", "critical")
    assert body["remediation_steps"] == ANSWER["remediation_steps"]
    assert (body["model"], body["requested_by"]) == ("claude-opus-5-5", "analyst@example.com")
    assert client.get(url(finding_id)).json()["summary"] == ANSWER["summary"]


def test_only_metadata_is_sent(client: TestClient, claude: FakeClaude) -> None:
    client.post(url(finding()))

    [prompt] = claude.prompts
    facts = json.loads(prompt.split("\n\n", 1)[1])
    assert facts["file_path"] == "config/settings.py"
    assert facts["provider_accepts_credential"] == "active"
    assert facts["has_owner"] is True
    assert "Jane Developer" not in prompt  # commit authors are not sent
    assert "payments-team" not in prompt  # nor owner names


def test_off_by_default(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, claude: FakeClaude
) -> None:
    monkeypatch.setattr(settings, "ai_analysis_enabled", False)

    response = client.post(url(finding()))

    assert response.status_code == 409
    assert "AI_ANALYSIS_ENABLED" in response.json()["detail"]
    assert claude.prompts == []
    assert client.get("/api/v1/findings/ai-analysis/status").json()["enabled"] is False


def test_the_daily_limit_stops_requests(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, claude: FakeClaude
) -> None:
    monkeypatch.setattr(settings, "ai_analysis_daily_limit", 1)
    finding_id = finding()

    assert client.post(url(finding_id)).status_code == 201
    response = client.post(url(finding_id))

    assert response.status_code == 429
    assert len(claude.prompts) == 1


@pytest.mark.parametrize(
    ("text", "stop_reason", "message"),
    [
        (json.dumps(ANSWER), "refusal", "declined"),
        ('{"verdict": "likely', "max_tokens", "incomplete"),
        (json.dumps({**ANSWER, "verdict": "definitely"}), "end_turn", "expected format"),
        ("not json", "end_turn", "expected format"),
    ],
)
def test_bad_answers_are_not_stored(
    client: TestClient, claude: FakeClaude, text: str, stop_reason: str, message: str
) -> None:
    claude.text, claude.stop_reason = text, stop_reason
    finding_id = finding()

    response = client.post(url(finding_id))

    assert response.status_code == 502
    assert message in response.json()["detail"]
    assert client.get(url(finding_id)).status_code == 404


def test_viewers_read_but_cannot_spend(client: TestClient, claude: FakeClaude) -> None:
    finding_id = finding()
    client.post(url(finding_id))
    app.dependency_overrides[get_current_user] = lambda: make_user(Role.VIEWER)

    assert client.get(url(finding_id)).status_code == 200
    assert client.post(url(finding_id)).status_code == 403
    assert len(claude.prompts) == 1


def test_missing_finding(client: TestClient) -> None:
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.post(url(missing)).status_code == 404
    assert client.get(url(missing)).status_code == 404


def test_the_latest_analysis_wins(client: TestClient, claude: FakeClaude) -> None:
    finding_id = finding()
    client.post(url(finding_id))
    claude.text = json.dumps({**ANSWER, "priority": "high"})
    client.post(url(finding_id))

    assert client.get(url(finding_id)).json()["priority"] == "high"


def test_the_claude_request_uses_json_output_and_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    import anthropic
    from pydantic import SecretStr

    from backend.app.analysis import ai

    captured: dict = {}

    class Block:
        type = "text"
        text = json.dumps(ANSWER)

    class Usage:
        input_tokens, output_tokens = 10, 5

    class Response:
        content = [Block()]
        stop_reason = "end_turn"
        model = "claude-opus-5-5"
        usage = Usage()

    class FakeMessages:
        def create(self, **kwargs: object) -> Response:
            captured.update(kwargs)
            return Response()

    class FakeClient:
        def __init__(self, **kwargs: object) -> None:
            captured["client"] = kwargs
            self.beta = type("Beta", (), {"messages": FakeMessages()})()

    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr("sk-ant-test"))

    answer = ai.ask_claude("Assess this finding: {}")

    assert answer.text == json.dumps(ANSWER)
    assert captured["client"]["api_key"] == "sk-ant-test"
    assert captured["model"] == settings.ai_model == "claude-opus-5-5"
    assert captured["fallbacks"] == "default"
    assert captured["betas"] == [ai.FALLBACK_BETA]
    assert captured["output_config"]["format"]["schema"] == ai.OUTPUT_SCHEMA
    assert "thinking" not in captured  # always adaptive on this model


def test_api_errors_become_safe_messages(monkeypatch: pytest.MonkeyPatch) -> None:
    import anthropic

    from backend.app.analysis import ai

    class FailingClient:
        def __init__(self, **kwargs: object) -> None:
            def create(**_: object) -> None:
                raise anthropic.APIConnectionError(request=None)  # type: ignore[arg-type]

            self.beta = type(
                "Beta", (), {"messages": type("M", (), {"create": staticmethod(create)})()}
            )()

    monkeypatch.setattr(anthropic, "Anthropic", FailingClient)

    with pytest.raises(ai.AIUnavailableError, match="could not reach Claude"):
        ai.ask_claude("x")
