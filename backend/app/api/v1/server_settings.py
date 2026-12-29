"""The server's effective configuration, for admins (``settings:read``).

Configuration comes from environment variables and is read-only here: the page tells an
admin what the server is running with, and they change it by editing the environment and
restarting. Every value is listed explicitly, so a new setting is never exposed by
accident. Secrets are reported only as set or not set, and the database URL without its
password.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.config import DEVELOPMENT_JWT_SECRET, Settings, settings

router = APIRouter(
    prefix="/settings",
    tags=["settings"],
    dependencies=[Depends(require_permission(Permission.SETTINGS_READ))],
    responses=AUTH_RESPONSES,
)

SettingValue = bool | int | float | str | list[str] | None


class SettingItem(BaseModel):
    name: str
    """The environment variable that sets it."""
    label: str
    value: SettingValue
    """For a secret, whether it is set (``true``/``false``); never the secret itself."""
    secret: bool = False


class SettingSection(BaseModel):
    title: str
    items: list[SettingItem]


class ServerSettingsResponse(BaseModel):
    environment: str
    production: bool
    sections: list[SettingSection]


def _list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _database_url(value: str) -> str:
    try:
        return make_url(value).render_as_string(hide_password=True)
    except ArgumentError:
        return "(invalid URL)"


def _item(name: str, label: str, value: SettingValue) -> SettingItem:
    return SettingItem(name=name, label=label, value=value)


def _secret(name: str, label: str, is_set: bool) -> SettingItem:
    return SettingItem(name=name, label=label, value=is_set, secret=True)


def describe_settings(config: Settings) -> ServerSettingsResponse:
    jwt_custom = config.jwt_secret_key.get_secret_value() != DEVELOPMENT_JWT_SECRET
    sections = [
        SettingSection(
            title="General",
            items=[
                _item("ENVIRONMENT", "Environment", config.environment),
                _item("LOG_LEVEL", "Log level", config.log_level),
                _item("LOG_FORMAT", "Log format", config.log_format),
                _item("PLUGINS", "Plugins allowed to load", _list(config.plugins)),
                _item("DATABASE_URL", "Database", _database_url(config.database_url)),
            ],
        ),
        SettingSection(
            title="Authentication",
            items=[
                _secret(
                    "SECRET_FINGERPRINT_KEY",
                    "Secret fingerprint key (else the token signing secret)",
                    config.secret_fingerprint_key is not None,
                ),
                _secret(
                    "JWT_SECRET_KEY",
                    "Token signing secret (not the development default)",
                    jwt_custom,
                ),
                _item(
                    "ACCESS_TOKEN_EXPIRE_SECONDS",
                    "Session length (seconds)",
                    config.access_token_expire_seconds,
                ),
                _item(
                    "SELF_REGISTRATION_ENABLED",
                    "Self-registration",
                    config.self_registration_enabled,
                ),
                _item(
                    "LOGIN_RATE_LIMIT_ENABLED", "Login throttling", config.login_rate_limit_enabled
                ),
                _item(
                    "LOGIN_MAX_FAILURES_PER_ACCOUNT",
                    "Failed sign-ins allowed per account",
                    config.login_max_failures_per_account,
                ),
                _item(
                    "LOGIN_MAX_FAILURES_PER_IP",
                    "Failed sign-ins allowed per IP address",
                    config.login_max_failures_per_ip,
                ),
                _item(
                    "LOGIN_FAILURE_WINDOW_SECONDS",
                    "Failed sign-in window (seconds)",
                    config.login_failure_window_seconds,
                ),
            ],
        ),
        SettingSection(
            title="HTTP",
            items=[
                _item("CORS_ALLOWED_ORIGINS", "CORS origins", config.cors_origins),
                _item(
                    "HSTS_MAX_AGE_SECONDS", "HSTS max-age (seconds)", config.hsts_max_age_seconds
                ),
            ],
        ),
        SettingSection(
            title="Scans",
            items=[
                _item(
                    "SCAN_ALLOWED_BASE_DIRS",
                    "Local directories that may be scanned",
                    _list(config.scan_allowed_base_dirs),
                ),
                _item(
                    "SCAN_TIMEOUT_SECONDS", "Scan timeout (seconds)", config.scan_timeout_seconds
                ),
                _item("MAX_CONCURRENT_SCANS", "Concurrent scans", config.max_concurrent_scans),
                _item(
                    "MAX_CONCURRENT_SCANS_PER_WORKSPACE",
                    "Unfinished scans per workspace without server access",
                    config.max_concurrent_scans_per_workspace,
                ),
                _item(
                    "MAX_FINDINGS_PER_SCAN", "Findings kept per scan", config.max_findings_per_scan
                ),
                _item(
                    "SCAN_REMOTE_ALLOWED_SCHEMES",
                    "Remote URL schemes",
                    _list(config.scan_remote_allowed_schemes),
                ),
                _item(
                    "SCAN_REMOTE_ALLOWED_HOSTS",
                    "Remote hosts",
                    _list(config.scan_remote_allowed_hosts),
                ),
                _item(
                    "SCAN_REMOTE_ALLOW_PRIVATE_HOSTS",
                    "Private network hosts allowed",
                    config.scan_remote_allow_private_hosts,
                ),
                _item(
                    "SCAN_REMOTE_MAX_SIZE_MB",
                    "Clone size limit (MB)",
                    config.scan_remote_max_size_mb,
                ),
                _secret(
                    "SCAN_REMOTE_TOKEN",
                    "Token for private repositories",
                    config.scan_remote_token is not None,
                ),
                _item(
                    "SCAN_REMOTE_TOKEN_HOSTS",
                    "Hosts the token is sent to",
                    _list(config.scan_remote_token_hosts),
                ),
                _item("SCAN_WORK_DIR", "Clone directory", config.scan_work_dir or None),
            ],
        ),
        SettingSection(
            title="Exposure analysis",
            items=[
                _item(
                    "EXPOSURE_DETECTION_ENABLED",
                    "Detect public GitHub, GitLab and Bitbucket repositories",
                    config.exposure_detection_enabled,
                ),
                _item(
                    "EXPOSURE_DETECTION_TIMEOUT_SECONDS",
                    "Detection timeout (seconds)",
                    config.exposure_detection_timeout_seconds,
                ),
            ],
        ),
        SettingSection(
            title="Git platforms",
            items=[
                _secret(
                    "GITHUB_WEBHOOK_SECRET",
                    "GitHub webhook secret (integration on)",
                    config.github_webhook_secret is not None,
                ),
                _secret(
                    "GITHUB_TOKEN",
                    "GitHub token for commit statuses",
                    config.github_token is not None,
                ),
                _secret(
                    "GITLAB_WEBHOOK_SECRET",
                    "GitLab webhook secret (integration on)",
                    config.gitlab_webhook_secret is not None,
                ),
                _secret(
                    "GITLAB_TOKEN",
                    "GitLab token for commit statuses",
                    config.gitlab_token is not None,
                ),
                _secret(
                    "BITBUCKET_WEBHOOK_SECRET",
                    "Bitbucket webhook secret (integration on)",
                    config.bitbucket_webhook_secret is not None,
                ),
                _secret(
                    "BITBUCKET_TOKEN",
                    "Bitbucket token for commit statuses",
                    config.bitbucket_token is not None,
                ),
                _item(
                    "PLATFORM_CHECK_FAIL_ON",
                    "Statuses fail at this severity or above",
                    config.platform_check_fail_on,
                ),
                _item(
                    "PUBLIC_URL",
                    "Sentinel's address, for links in statuses",
                    config.public_url or None,
                ),
            ],
        ),
        SettingSection(
            title="Kubernetes",
            items=[
                _item("KUBERNETES_ENABLED", "Kubernetes targets", config.kubernetes_enabled),
                _item(
                    "KUBECONFIG",
                    "Kubeconfig file (else KUBECONFIG, ~/.kube/config)",
                    config.kubeconfig or None,
                ),
                _item(
                    "KUBERNETES_SECRET_MAX_AGE_DAYS",
                    "Secrets are stale after (days)",
                    config.kubernetes_secret_max_age_days,
                ),
                _item(
                    "KUBERNETES_MAX_OBJECTS",
                    "Objects read per kind and namespace",
                    config.kubernetes_max_objects,
                ),
                _item(
                    "KUBERNETES_TIMEOUT_SECONDS",
                    "API timeout (seconds)",
                    config.kubernetes_timeout_seconds,
                ),
            ],
        ),
        SettingSection(
            title="AWS",
            items=[
                _item("AWS_ENABLED", "AWS targets", config.aws_enabled),
                _item(
                    "AWS_ACCESS_KEY_MAX_AGE_DAYS",
                    "Access keys are stale after (days)",
                    config.aws_access_key_max_age_days,
                ),
                _item(
                    "AWS_SECRET_MAX_AGE_DAYS",
                    "Secrets are stale after (days)",
                    config.aws_secret_max_age_days,
                ),
                _item(
                    "AWS_READ_SECRET_VALUES",
                    "Read stale secrets' values to link them to leaks",
                    config.aws_read_secret_values,
                ),
                _item("AWS_S3_MAX_OBJECTS", "Objects read per bucket", config.aws_s3_max_objects),
                _item(
                    "AWS_S3_MAX_OBJECT_KB", "Object size limit (KB)", config.aws_s3_max_object_kb
                ),
                _item("AWS_TIMEOUT_SECONDS", "API timeout (seconds)", config.aws_timeout_seconds),
            ],
        ),
        SettingSection(
            title="AI-assisted analysis",
            items=[
                _item("AI_ANALYSIS_ENABLED", "AI can assess findings", config.ai_analysis_enabled),
                _item("AI_PROVIDER", "Provider asked", config.ai_provider),
                _item("AI_MODEL", "Claude model", config.ai_model),
                _secret(
                    "ANTHROPIC_API_KEY",
                    "Anthropic API key (else an ant auth login profile)",
                    config.anthropic_api_key is not None,
                ),
                _item("GROQ_MODEL", "Groq model", config.groq_model),
                _secret("GROQ_API_KEY", "Groq API key", config.groq_api_key is not None),
                _item(
                    "AI_ANALYSIS_DAILY_LIMIT", "Analyses per day", config.ai_analysis_daily_limit
                ),
                _item(
                    "AI_ANALYSIS_WORKSPACE_DAILY_LIMIT",
                    "Analyses per day per workspace without server access",
                    config.ai_analysis_workspace_daily_limit,
                ),
            ],
        ),
        SettingSection(
            title="Secret validation",
            items=[
                _item(
                    "SECRET_VALIDATION_ENABLED",
                    "Check whether credentials are live",
                    config.secret_validation_enabled,
                ),
                _item(
                    "SECRET_VALIDATION_TIMEOUT_SECONDS",
                    "Check timeout (seconds)",
                    config.secret_validation_timeout_seconds,
                ),
                _item(
                    "SECRET_VALIDATION_MAX_CHECKS",
                    "Checks per scan",
                    config.secret_validation_max_checks,
                ),
            ],
        ),
        SettingSection(
            title="Webhooks",
            items=[
                _item(
                    "WEBHOOK_ALLOW_PRIVATE_HOSTS",
                    "Private network destinations allowed",
                    config.webhook_allow_private_hosts,
                ),
                _item(
                    "WEBHOOK_TIMEOUT_SECONDS",
                    "Delivery timeout (seconds)",
                    config.webhook_timeout_seconds,
                ),
            ],
        ),
        SettingSection(
            title="Observability",
            items=[
                _item("METRICS_ENABLED", "Prometheus metrics", config.metrics_enabled),
                _secret("METRICS_TOKEN", "Metrics scrape token", config.metrics_token is not None),
                _item("TRACING_ENABLED", "OpenTelemetry tracing", config.tracing_enabled),
                _item("TRACING_SERVICE_NAME", "Tracing service name", config.tracing_service_name),
                _item("TRACING_SAMPLE_RATIO", "Trace sample ratio", config.tracing_sample_ratio),
            ],
        ),
    ]
    return ServerSettingsResponse(
        environment=config.environment, production=config.is_production, sections=sections
    )


@router.get("", response_model=ServerSettingsResponse)
def get_server_settings() -> ServerSettingsResponse:
    """The configuration this server is running with. Secrets are reported as set or not."""
    return describe_settings(settings)
