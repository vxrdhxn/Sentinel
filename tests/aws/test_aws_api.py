"""AWS targets through the API: registration, connection checks and scans."""

import shutil
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import database
from backend.app.api.v1.aws import get_aws_reader_factory
from backend.app.api.v1.scans import get_scanner_registry
from backend.app.aws.reader import AwsConnectionError
from backend.app.aws.scanner import AwsScanner
from backend.app.config import settings
from backend.app.main import app
from backend.app.models.finding import Finding, FindingStatus
from backend.app.scans.configuration import ScannerRegistry
from tests.aws.test_scanner import AWS_KEY, FakeAccount

pytestmark = pytest.mark.usefixtures("admin_user")
needs_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)


@pytest.fixture
def account() -> FakeAccount:
    return FakeAccount()


@pytest.fixture
def client(postgres_engine, account, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "aws_enabled", True)
    registry = ScannerRegistry({"aws": lambda: AwsScanner(reader_factory=account)})
    app.dependency_overrides[get_aws_reader_factory] = lambda: account
    app.dependency_overrides[get_scanner_registry] = lambda: registry
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_aws_reader_factory, None)
        app.dependency_overrides.pop(get_scanner_registry, None)


def register(client: TestClient):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/targets", json={"id": "prod", "provider": "aws", "url": "aws://default"}
    )


def scan(client: TestClient) -> dict:
    response = client.post("/api/v1/scans", json={"target_id": "prod"})
    assert response.status_code == 202, response.text
    return client.get(f"/api/v1/scans/{response.json()['scan_id']}").json()


def test_aws_targets_are_registered_only_while_aws_is_on(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "aws_enabled", False)
    refused = register(client)
    assert refused.status_code == 422
    assert "AWS_ENABLED" in refused.text
    assert client.get("/api/v1/aws/profiles").json() == {"enabled": False, "profiles": []}

    monkeypatch.setattr(settings, "aws_enabled", True)
    assert register(client).status_code == 201


def test_profiles_are_listed_without_credentials(
    client: TestClient, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    credentials = tmp_path / "credentials"
    credentials.write_text(
        "[default]\naws_access_key_id=a\naws_secret_access_key=very-secret\n"
        "[audit]\naws_access_key_id=b\naws_secret_access_key=very-secret\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(credentials))
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))

    response = client.get("/api/v1/aws/profiles")

    assert response.json() == {"enabled": True, "profiles": ["audit", "default"]}
    assert "very-secret" not in response.text


def test_the_check_says_what_a_scan_could_read(client: TestClient, account: FakeAccount) -> None:
    register(client)
    account.denied = {"iam"}
    account.files = {"a-bucket": {}, "b-bucket": {}}

    body = client.post("/api/v1/aws/targets/prod/check").json()

    assert body == {
        "ok": True,
        "account": "123456789012",
        "arn": "arn:aws:iam::123456789012:user/sentinel-scanner",
        "regions": ["us-east-1"],
        "bucket_count": 2,
        "services": [
            {"name": "IAM", "ok": False},
            {"name": "Secrets Manager (us-east-1)", "ok": True},
            {"name": "S3", "ok": True},
        ],
        "error": None,
    }
    assert client.post("/api/v1/aws/targets/missing/check").status_code == 404


def test_bad_credentials_are_explained(client: TestClient, account: FakeAccount) -> None:
    register(client)
    account.identity_error = AwsConnectionError("AWS refused the credentials (ExpiredToken)")

    assert "ExpiredToken" in client.post("/api/v1/aws/targets/prod/check").json()["error"]
    failed = scan(client)
    assert failed["status"] == "failed"
    assert failed["error"] == "AWS refused the credentials (ExpiredToken)"


@needs_gitleaks
def test_a_scan_records_cloud_findings_and_scores_public_buckets_higher(
    client: TestClient, account: FakeAccount
) -> None:
    register(client)
    leak = f"aws_key={AWS_KEY}".encode()
    account.files = {"private": {"app.env": leak}, "website": {"app.env": leak}}
    account.public = {"website"}

    done = scan(client)

    assert done["status"] == "completed", done
    assert done["exposure"] == "internal"
    with database.SessionLocal() as db:
        findings = {item.file_path: item for item in db.scalars(select(Finding)).all()}
    assert set(findings) == {"s3/private/app.env", "s3/website/app.env"}
    assert {item.source for item in findings.values()} == {"cloud"}
    assert findings["s3/website/app.env"].risk_score > findings["s3/private/app.env"].risk_score


@needs_gitleaks
def test_an_incomplete_scan_does_not_verify_remediation(
    client: TestClient, account: FakeAccount
) -> None:
    """Losing access to a bucket must not look like the leak in it was fixed."""
    register(client)
    account.files = {"b": {"app.env": f"aws_key={AWS_KEY}".encode()}, "open": {}}
    scan(client)
    with database.SessionLocal() as db:
        finding = db.scalars(select(Finding)).one()
        finding.status = FindingStatus.REMEDIATED
        db.commit()

    account.denied = {"b"}
    assert scan(client)["status"] == "completed"
    with database.SessionLocal() as db:
        assert db.scalars(select(Finding)).one().verification_status is None

    account.denied = set()
    account.files["b"] = {}
    scan(client)
    with database.SessionLocal() as db:
        assert db.scalars(select(Finding)).one().verification_status == "verified"


def test_aws_targets_refuse_git_options(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/api/v1/scans", json={"target_id": "prod", "options": {"scan_history": True}}
    )

    assert response.status_code == 422
    assert "do not apply to AWS" in response.text
