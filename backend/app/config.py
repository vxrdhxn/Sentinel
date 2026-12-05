from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel"
    # Used only by the test suite, which points the whole test process at it and creates
    # it if missing. Its name must contain "test" (see tests/postgres.py).
    test_database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel_test"

    jwt_secret_key: SecretStr = SecretStr(
        "development-only-insecure-secret-change-this-before-production-2026"
    )
    access_token_expire_seconds: int = Field(default=3600, gt=0)

    scan_allowed_base_dirs: str = ""
    scan_timeout_seconds: float = Field(default=300.0, gt=0)
    max_concurrent_scans: int = Field(default=3, ge=1)
    max_findings_per_scan: int = Field(default=1000, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
