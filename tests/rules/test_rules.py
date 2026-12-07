"""Custom detection rules: validation and the generated Gitleaks config (#136)."""

import subprocess
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.rules.gitleaks_config import build_gitleaks_config
from backend.app.rules.models import DetectionRule
from backend.app.scanners.git import scanner as git_scanner_module
from backend.app.scanners.git.scanner import GitScanner
from backend.app.scanners.models import ScanInput

ACME_REGEX = r"acme_live_[A-Za-z0-9]{24}"


def rule(**overrides: object) -> DetectionRule:
    values: dict[str, object] = {
        "id": "acme-api-token",
        "description": "ACME internal API token",
        "regex": ACME_REGEX,
        "keywords": ["acme_live_"],
    }
    values.update(overrides)
    return DetectionRule(**values)


def test_valid_rule() -> None:
    created = rule(keywords=["ACME_live_", "acme_live_", " "])

    assert created.keywords == ["acme_live_"]
    assert created.gitleaks_id == "sentinel-custom-acme-api-token"


@pytest.mark.parametrize(
    ("regex", "message"),
    [
        (r"(?=secret)\w+", "lookahead"),
        (r"(?<!x)key\w+", "lookbehind"),
        (r"(a)\1", "backreferences"),
        (r"(?P<x>a)(?P=x)", "backreferences"),
        (r"(?>abc)", "atomic"),
        (r"a++", "possessive"),
        (r"[unclosed", "invalid regex"),
        (r"x*", "empty text"),
        ("", "empty"),
        ("a" * 1001, "at most"),
    ],
)
def test_invalid_regexes(regex: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        rule(regex=regex)


@pytest.mark.parametrize(
    "overrides",
    [
        {"id": "Has Spaces"},
        {"id": "x"},
        {"id": "-leading"},
        {"keywords": ["has space"]},
        {"keywords": [f"k{i:02}" for i in range(11)]},
        {"entropy": 9},
        {"description": ""},
    ],
)
def test_invalid_fields(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        rule(**overrides)


def test_no_enabled_rules_means_no_config() -> None:
    assert build_gitleaks_config([]) is None
    assert build_gitleaks_config([rule(enabled=False)]) is None


def test_config_extends_the_default_rules(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("GITLEAKS_CONFIG", raising=False)
    tricky = rule(id="quotes", description=r'say "hi" \ bye', regex=r'key="[a-z]{20}"', entropy=3.5)

    config = tomllib.loads(build_gitleaks_config([rule(), tricky, rule(id="off", enabled=False)]))

    assert config["extend"] == {"useDefault": True}
    assert [item["id"] for item in config["rules"]] == [
        "sentinel-custom-acme-api-token",
        "sentinel-custom-quotes",
    ]
    quotes = config["rules"][1]
    assert quotes["regex"] == r'key="[a-z]{20}"'
    assert quotes["description"] == r'say "hi" \ bye'
    assert quotes["entropy"] == 3.5
    assert "keywords" in config["rules"][0]


def test_config_extends_an_operator_config(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("GITLEAKS_CONFIG", "/etc/gitleaks/org.toml")

    config = tomllib.loads(build_gitleaks_config([rule()]) or "")

    assert config["extend"] == {"path": "/etc/gitleaks/org.toml"}


needs_gitleaks = pytest.mark.skipif(
    git_scanner_module.shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)


def make_repository(tmp_path: Path, content: str) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    (tmp_path / "client.py").write_text(content)
    git("add", "-A")
    git("commit", "-q", "-m", "add client")
    return tmp_path


@needs_gitleaks
def test_real_scan_finds_custom_tokens_and_keeps_builtin_rules(tmp_path: Path) -> None:
    repository = make_repository(
        tmp_path,
        'ACME_TOKEN = "acme_live_Q7x2Lp9Vt4Rk8Wm3Zs6Nb1Hd"\n'
        'GITHUB_TOKEN = "ghp_R8x2mQ4vT9kLp3sW7nB1cZ6yH0jF5dA2gE4u"\n',
    )
    scan_input = ScanInput(target_id="repo", content="", extra={"repository_path": str(repository)})

    with_rule = GitScanner(custom_rules=[rule()]).scan(scan_input)
    without = GitScanner().scan(scan_input)
    disabled = GitScanner(custom_rules=[rule(enabled=False)]).scan(scan_input)

    methods = {result.metadata.detection_method for result in with_rule}
    assert "sentinel-custom-acme-api-token" in methods
    assert any("github" in method for method in methods)
    assert all(r.metadata.detection_method != "sentinel-custom-acme-api-token" for r in without)
    assert {r.metadata.detection_method for r in disabled} == {
        r.metadata.detection_method for r in without
    }
