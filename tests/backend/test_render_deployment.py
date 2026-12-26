"""render.yaml and its image must not drift from the settings and the backend image."""

import re
from pathlib import Path

import yaml

from backend.app.config import Settings

ROOT = Path(__file__).resolve().parents[2]
# Read by uvicorn, not by Sentinel.
SERVER_VARIABLES = {"FORWARDED_ALLOW_IPS"}


def _service() -> dict:
    [service] = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))["services"]
    return service


def _pinned(dockerfile: str) -> dict[str, str]:
    text = (ROOT / dockerfile).read_text(encoding="utf-8")
    return dict(re.findall(r"^ARG (\w+)=(\S+)$", text, flags=re.MULTILINE))


def test_every_variable_is_a_setting_with_a_valid_value() -> None:
    variables = {item["key"]: item for item in _service()["envVars"]}
    unknown = {
        key
        for key in variables.keys() - SERVER_VARIABLES
        if key.lower() not in Settings.model_fields
    }
    assert unknown == set()

    values = {key.lower(): item["value"] for key, item in variables.items() if "value" in item}
    settings = Settings(
        _env_file=None,
        database_url="postgresql://someone:something@db.example.com/sentinel",
        jwt_secret_key="r" * 44,
        **{key: value for key, value in values.items() if key in Settings.model_fields},
    )
    assert settings.is_production
    assert not settings.self_registration_enabled
    assert not settings.metrics_enabled


def test_no_secret_is_written_in_the_file() -> None:
    for item in _service()["envVars"]:
        if item["key"] in {"DATABASE_URL", "JWT_SECRET_KEY", "SECRET_FINGERPRINT_KEY"}:
            assert "value" not in item


def test_the_image_exists_and_pins_what_the_backend_image_pins() -> None:
    dockerfile = _service()["dockerfilePath"]
    assert _pinned(dockerfile) == _pinned("backend/Dockerfile")
