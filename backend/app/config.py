from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

DEVELOPMENT_JWT_SECRET = "development-only-insecure-secret-change-this-before-production-2026"
MIN_PRODUCTION_JWT_SECRET_LENGTH = 32
_DEFAULT_DATABASE_CREDENTIALS = ("postgres", "postgres")


class Settings(BaseSettings):
    environment: str = "development"
    log_level: str = "INFO"
    # "json": one JSON object per line, for log collectors; "text": human-readable (#121).
    log_format: Literal["text", "json"] = "text"
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel"
    # Used only by the test suite, which points the whole test process at it and creates
    # it if missing. Its name must contain "test" (see tests/postgres.py).
    test_database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel_test"

    jwt_secret_key: SecretStr = SecretStr(DEVELOPMENT_JWT_SECRET)
    # Key for fingerprinting secret values, which links the same credential found in
    # several places (context analysis). Defaults to JWT_SECRET_KEY; changing it means
    # occurrences found before and after the change are not linked to each other.
    secret_fingerprint_key: SecretStr | None = None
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

    # Directory of the built frontend, for running everything in one container (see
    # deploy/render). Empty: the API serves no pages, and nginx serves the app.
    web_dir: str = ""

    # OpenTelemetry tracing (#158). The OTLP endpoint comes from the standard
    # OTEL_EXPORTER_OTLP_ENDPOINT variable (default http://localhost:4318).
    tracing_enabled: bool = False
    tracing_service_name: str = Field(default="sentinel-api", min_length=1, max_length=100)
    tracing_sample_ratio: float = Field(default=1.0, ge=0.0, le=1.0)

    # Prometheus metrics at GET /metrics (#138). With a token, scrapers must send
    # "Authorization: Bearer <token>".
    metrics_enabled: bool = True
    metrics_token: SecretStr | None = None

    scan_allowed_base_dirs: str = ""
    scan_timeout_seconds: float = Field(default=300.0, gt=0)
    max_concurrent_scans: int = Field(default=3, ge=1)
    # Unfinished scans one workspace may have, so nobody can take every slot. The workspace
    # with server access is only bound by max_concurrent_scans.
    max_concurrent_scans_per_workspace: int = Field(default=1, ge=1)
    max_findings_per_scan: int = Field(default=1000, ge=1)

    # Remote repositories (#101). Comma-separated lists. "*" in the host list allows any
    # public host; private and local network addresses stay refused unless allowed below.
    scan_remote_allowed_schemes: str = "https"
    scan_remote_allowed_hosts: str = "github.com,gitlab.com,bitbucket.org"
    scan_remote_allow_private_hosts: bool = False
    scan_remote_max_size_mb: int = Field(default=500, ge=1)

    # Webhooks (#150). Private and local network destinations (and plain http) are refused
    # unless allowed, so a webhook cannot be used to reach internal services.
    webhook_allow_private_hosts: bool = False
    webhook_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    # Secret validation (#156): send detected tokens to the provider that issued them to see
    # whether they still work. Off by default, because the token leaves this server.
    secret_validation_enabled: bool = False
    secret_validation_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    secret_validation_max_checks: int = Field(default=50, ge=1, le=1000)
    # Exposure analysis: ask GitHub, GitLab or Bitbucket whether a scanned repository is
    # public (anonymously; only the repository's owner and name are sent). Scans started
    # without an explicit exposure use the answer; off, they assume "internal".
    exposure_detection_enabled: bool = True
    exposure_detection_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    # Git platform integrations: GitHub, GitLab and Bitbucket call
    # POST /api/v1/integrations/{platform}/events on pushes and pull requests, signed with
    # the webhook secret; Sentinel scans the branch and reports a commit status with the
    # token. An integration without a webhook secret is off.
    github_webhook_secret: SecretStr | None = None
    github_token: SecretStr | None = None
    gitlab_webhook_secret: SecretStr | None = None
    gitlab_token: SecretStr | None = None
    bitbucket_webhook_secret: SecretStr | None = None
    bitbucket_token: SecretStr | None = None
    # Commit statuses fail when the scan finds open secrets of at least this severity.
    platform_check_fail_on: Literal["low", "medium", "high", "critical"] = "high"
    platform_status_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    # Where users open Sentinel, e.g. https://sentinel.example.com; statuses link to the
    # scan there. Empty: statuses have no link.
    public_url: str = ""
    # Kubernetes targets (kubernetes://<context>): contexts of this kubeconfig file (empty:
    # the KUBECONFIG variable, then ~/.kube/config), or in-cluster when Sentinel runs in a
    # pod. Credentials stay in the file; the database only holds context names.
    kubernetes_enabled: bool = False
    kubeconfig: str = ""
    kubernetes_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    # Secrets whose data has not changed for this many days are reported as stale.
    kubernetes_secret_max_age_days: int = Field(default=90, ge=1, le=3650)
    # Cap on objects read per kind and namespace, so a huge cluster cannot exhaust memory.
    kubernetes_max_objects: int = Field(default=2000, ge=1, le=100_000)
    # AWS targets (aws://<profile>): profiles of the server's AWS configuration, or the
    # standard credential chain (environment, instance or task role) for "default".
    # Credentials stay there; the database only holds profile names.
    aws_enabled: bool = False
    aws_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    # Active IAM access keys older than this are reported.
    aws_access_key_max_age_days: int = Field(default=90, ge=1, le=3650)
    # Secrets Manager secrets not changed for this many days are reported as stale.
    aws_secret_max_age_days: int = Field(default=90, ge=1, le=3650)
    # Read the values of stale secrets, in memory, to link them to the same value leaked
    # elsewhere. Needs secretsmanager:GetSecretValue; off, only metadata is read.
    aws_read_secret_values: bool = False
    # Limits on what is downloaded from S3: objects per bucket, and their size.
    aws_s3_max_objects: int = Field(default=500, ge=1, le=100_000)
    aws_s3_max_object_kb: int = Field(default=512, ge=1, le=10_240)
    # Plugins (entry points "sentinel.scanners" and "sentinel.notifiers") to load, by name,
    # comma-separated. A plugin runs inside the API, so none load unless listed here.
    plugins: str = ""
    # AI-assisted analysis: ask a language model to assess a finding. Off by default.
    # "anthropic" is Claude (pay per token); "groq" serves open models and has a free plan.
    ai_analysis_enabled: bool = False
    ai_provider: Literal["anthropic", "groq"] = "anthropic"
    # Without ANTHROPIC_API_KEY the SDK uses an `ant auth login` profile.
    anthropic_api_key: SecretStr | None = None
    ai_model: str = Field(default="claude-opus-5-5", min_length=1, max_length=100)
    groq_api_key: SecretStr | None = None
    # Must support strict JSON schema output.
    groq_model: str = Field(default="openai/gpt-oss-120b", min_length=1, max_length=100)
    # For the whole server, and for each workspace without server access.
    ai_analysis_daily_limit: int = Field(default=100, ge=1, le=100_000)
    ai_analysis_workspace_daily_limit: int = Field(default=20, ge=1, le=100_000)
    ai_analysis_timeout_seconds: float = Field(default=120.0, gt=0, le=600)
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
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @model_validator(mode="after")
    def refuse_insecure_production_defaults(self) -> "Settings":
        """In production, fail at startup rather than run with development defaults (#119).

        The message lists every problem and never includes the offending values.
        """
        if not self.is_production:
            return self
        problems = []
        secret = self.jwt_secret_key.get_secret_value()
        if secret == DEVELOPMENT_JWT_SECRET:
            problems.append("JWT_SECRET_KEY is the development default; set a random secret")
        elif len(secret) < MIN_PRODUCTION_JWT_SECRET_LENGTH:
            problems.append(
                f"JWT_SECRET_KEY must be at least {MIN_PRODUCTION_JWT_SECRET_LENGTH} characters"
            )
        if _uses_default_database_credentials(self.database_url):
            problems.append("DATABASE_URL uses the default postgres:postgres credentials")
        if not self.login_rate_limit_enabled:
            problems.append("LOGIN_RATE_LIMIT_ENABLED must stay true")
        if problems:
            raise ValueError("insecure settings for ENVIRONMENT=production: " + "; ".join(problems))
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_allowed_origins.split(",") if item.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def _uses_default_database_credentials(database_url: str) -> bool:
    try:
        url = make_url(database_url)
    except ArgumentError:
        return False
    return (url.username, url.password) == _DEFAULT_DATABASE_CREDENTIALS


settings = Settings()
