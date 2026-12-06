from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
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
    # Anyone who can reach the API may create a read-only viewer account (#127). Turn off
    # to let only admins create accounts (backend.scripts.manage_users).
    self_registration_enabled: bool = True

    # Login throttling (#102): failed sign-ins per client IP and per account within a
    # sliding window. Over the limit, login answers 429 with Retry-After.
    login_rate_limit_enabled: bool = True
    login_max_failures_per_account: int = Field(default=5, ge=1)
    login_max_failures_per_ip: int = Field(default=20, ge=1)
    login_failure_window_seconds: int = Field(default=900, ge=1)

    # Browser origins allowed to call the API cross-origin, comma-separated, for example
    # "http://localhost:5173". Empty: no CORS headers, so only same-origin pages can call
    # it (the frontend container proxies /api, so it needs none). "*" is refused.
    cors_allowed_origins: str = ""
    # Strict-Transport-Security max-age, sent on HTTPS responses; 0 turns it off.
    hsts_max_age_seconds: int = Field(default=31_536_000, ge=0)

    scan_allowed_base_dirs: str = ""
    scan_timeout_seconds: float = Field(default=300.0, gt=0)
    max_concurrent_scans: int = Field(default=3, ge=1)
    max_findings_per_scan: int = Field(default=1000, ge=1)

    # Remote repositories (#101). Comma-separated lists. "*" in the host list allows any
    # public host; private and local network addresses stay refused unless allowed below.
    scan_remote_allowed_schemes: str = "https"
    scan_remote_allowed_hosts: str = "github.com,gitlab.com,bitbucket.org"
    scan_remote_allow_private_hosts: bool = False
    scan_remote_max_size_mb: int = Field(default=500, ge=1)
    # Optional token for private repositories, sent only over HTTPS to these hosts.
    scan_remote_token: SecretStr | None = None
    scan_remote_token_hosts: str = "github.com"
    # Parent directory of the temporary clones; empty means the system temp directory.
    scan_work_dir: str = ""

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        for origin in (item.strip() for item in value.split(",")):
            if not origin:
                continue
            parts = urlsplit(origin)
            if origin == "*" or "*" in origin:
                raise ValueError("CORS_ALLOWED_ORIGINS must list origins; '*' is not allowed")
            if parts.scheme not in {"http", "https"} or not parts.netloc or parts.path:
                raise ValueError(
                    f"CORS_ALLOWED_ORIGINS entry {origin!r} must be an origin such as "
                    "https://sentinel.example.com (scheme and host, no path)"
                )
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_allowed_origins.split(",") if item.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
