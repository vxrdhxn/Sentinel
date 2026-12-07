import pytest
from pydantic import ValidationError

from backend.app.config import DEVELOPMENT_JWT_SECRET, Settings


def test_settings_load_from_environment(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings()

    assert settings.environment == "testing"
    assert settings.log_level == "DEBUG"


STRONG_SECRET = "x7Kq2pVb9mWn4rTz8sYc1dHf6gJl3aEo"
SAFE_DATABASE_URL = "postgresql+psycopg2://sentinel:s3cure-pass@db:5432/sentinel"


def production(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "jwt_secret_key": STRONG_SECRET,
        "database_url": SAFE_DATABASE_URL,
        **overrides,
    }
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_production_with_proper_settings_starts() -> None:
    settings = production()

    assert settings.is_production


@pytest.mark.parametrize("environment", ["production", "Production", " PRODUCTION "])
def test_production_is_matched_case_insensitively(environment: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY is the development default"):
        production(environment=environment, jwt_secret_key=DEVELOPMENT_JWT_SECRET)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"jwt_secret_key": DEVELOPMENT_JWT_SECRET}, "JWT_SECRET_KEY is the development default"),
        ({"jwt_secret_key": "short-secret"}, "JWT_SECRET_KEY must be at least 32 characters"),
        (
            {"database_url": "postgresql+psycopg2://postgres:postgres@db:5432/sentinel"},
            "DATABASE_URL uses the default postgres:postgres credentials",
        ),
        ({"login_rate_limit_enabled": False}, "LOGIN_RATE_LIMIT_ENABLED must stay true"),
    ],
)
def test_production_refuses_insecure_settings(overrides: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        production(**overrides)


def test_production_reports_every_problem_without_values() -> None:
    with pytest.raises(ValidationError) as excinfo:
        production(
            jwt_secret_key="short-secret",
            database_url="postgresql+psycopg2://postgres:postgres@db/sentinel",
            login_rate_limit_enabled=False,
        )

    text = str(excinfo.value)
    assert "JWT_SECRET_KEY" in text
    assert "DATABASE_URL" in text
    assert "LOGIN_RATE_LIMIT_ENABLED" in text
    assert "short-secret" not in text
    assert "postgres:postgres@db" not in text


@pytest.mark.parametrize("environment", ["development", "testing", "staging"])
def test_other_environments_keep_development_defaults(environment: str) -> None:
    settings = Settings(_env_file=None, environment=environment)  # type: ignore[call-arg]

    assert settings.jwt_secret_key.get_secret_value() == DEVELOPMENT_JWT_SECRET
    assert not settings.is_production
