"""Context analysis: file classification and value fingerprints."""

import pytest
from pydantic import SecretStr

from backend.app.analysis.context import (
    FileContext,
    classify_path,
    is_high_impact,
    value_fingerprint,
)
from backend.app.config import settings


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("tests/test_api.py", FileContext.TEST),
        ("src/app/__tests__/login.test.ts", FileContext.TEST),
        ("pkg/client_test.go", FileContext.TEST),
        ("spec/fixtures/keys.json", FileContext.TEST),
        ("examples/basic/config.py", FileContext.EXAMPLE),
        (".env.example", FileContext.EXAMPLE),
        ("config/app.sample.yml", FileContext.EXAMPLE),
        ("docs/setup.md", FileContext.DOCUMENTATION),
        ("README.md", FileContext.DOCUMENTATION),
        (".github/workflows/deploy.yml", FileContext.CI),
        (".gitlab-ci.yml", FileContext.CI),
        ("Jenkinsfile", FileContext.CI),
        ("infra/main.tf", FileContext.INFRASTRUCTURE),
        ("envs/prod.tfvars", FileContext.INFRASTRUCTURE),
        ("ansible/roles/db/vars.yml", FileContext.INFRASTRUCTURE),
        ("k8s/secret.yaml", FileContext.DEPLOYMENT),
        ("helm/values-prod.yaml", FileContext.DEPLOYMENT),
        ("docker-compose.prod.yml", FileContext.DEPLOYMENT),
        ("Dockerfile", FileContext.DEPLOYMENT),
        (".env", FileContext.CONFIGURATION),
        (".env.production", FileContext.CONFIGURATION),
        ("config/settings.py", FileContext.CONFIGURATION),
        ("app/application.properties", FileContext.CONFIGURATION),
        ("src/payments/client.py", FileContext.SOURCE),
        ("scripts/deploy.sh", FileContext.SOURCE),
        ("bin/blob.dat", FileContext.UNKNOWN),
        ("", FileContext.UNKNOWN),
        (None, FileContext.UNKNOWN),
        ("Windows\\Style\\tests\\keys.py", FileContext.TEST),
    ],
)
def test_classify_path(path: str | None, expected: FileContext) -> None:
    assert classify_path(path) is expected


def test_tests_win_over_the_file_type() -> None:
    # A Terraform file under tests/ is a fixture, not infrastructure.
    assert classify_path("tests/fixtures/main.tf") is FileContext.TEST


@pytest.mark.parametrize(
    "context", [FileContext.CI, FileContext.INFRASTRUCTURE, FileContext.DEPLOYMENT]
)
def test_pipeline_and_infrastructure_files_are_high_impact(context: FileContext) -> None:
    assert is_high_impact(context)


@pytest.mark.parametrize(
    "context", [FileContext.TEST, FileContext.SOURCE, FileContext.CONFIGURATION]
)
def test_other_files_are_not_high_impact(context: FileContext) -> None:
    assert not is_high_impact(context)


def test_fingerprint_links_equal_values_without_revealing_them() -> None:
    first = value_fingerprint("AKIA-value-one", key=b"k")
    assert first == value_fingerprint("AKIA-value-one", key=b"k")
    assert first != value_fingerprint("AKIA-value-two", key=b"k")
    assert first is not None and len(first) == 64
    assert "AKIA" not in first


def test_fingerprint_depends_on_the_key() -> None:
    assert value_fingerprint("same", key=b"one") != value_fingerprint("same", key=b"two")


def test_fingerprint_uses_the_configured_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "secret_fingerprint_key", SecretStr("dedicated-key"))
    assert value_fingerprint("same") == value_fingerprint("same", key=b"dedicated-key")
    monkeypatch.setattr(settings, "secret_fingerprint_key", None)
    expected = value_fingerprint("same", key=settings.jwt_secret_key.get_secret_value().encode())
    assert value_fingerprint("same") == expected


@pytest.mark.parametrize("value", [None, ""])
def test_no_value_no_fingerprint(value: str | None) -> None:
    assert value_fingerprint(value) is None
