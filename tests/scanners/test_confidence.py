"""Confidence scoring for detections (#133)."""

import pytest

from backend.app.scanners.confidence import (
    MIN_CONFIDENCE,
    is_generic_rule,
    looks_like_placeholder,
    score_confidence,
    shannon_entropy,
    signals,
)

REALISTIC = "wJalrXUtnFEMIK7MDENGbPxRfiCYzQ8vT3uN"


@pytest.mark.parametrize(
    ("rule", "generic"),
    [
        ("generic-api-key", True),
        ("generic-password", True),
        ("hashicorp-tf-password", True),
        ("aws-access-token", False),
        ("github-pat", False),
        ("private-key", False),
        ("slack-bot-token", False),
        ("stripe-access-token", False),
    ],
)
def test_rule_specificity(rule: str, generic: bool) -> None:
    assert is_generic_rule(rule) is generic


@pytest.mark.parametrize(
    "value",
    [
        "AKIAIOSFODNN7EXAMPLE",
        "changeme",
        "your-api-key-here",
        "${API_KEY}",
        "{{ secret }}",
        "<token>",
        "xxxxxxxxxxxxxxxx",
        "aaaaaaaaaaaa",
        "REDACTED",
        "test_secret",
    ],
)
def test_placeholders(value: str) -> None:
    assert looks_like_placeholder(value)


def test_realistic_values_are_not_placeholders() -> None:
    assert not looks_like_placeholder(REALISTIC)
    assert not looks_like_placeholder("ghp_R8x2mQ4vT9kLp3sW7nB1cZ6yH0jF5dA2gE4u")


def test_specific_rule_in_source_code_is_high_confidence() -> None:
    assert score_confidence("aws-access-token", REALISTIC, "src/billing/config.py") == 0.95


def test_generic_rule_is_lower_than_specific() -> None:
    generic = score_confidence("generic-api-key", REALISTIC, "src/app.py", entropy=4.6)
    specific = score_confidence("github-pat", REALISTIC, "src/app.py")

    assert generic == 0.6
    assert generic < specific


@pytest.mark.parametrize(
    "path",
    [
        "tests/test_client.py",
        "src/__tests__/api.ts",
        "fixtures/keys.json",
        "examples/demo.tfvars",
        "docs/setup.md",
        "README.md",
        "config/app.env.example",
        "pkg/client_test.go",
        "web/login.spec.ts",
    ],
)
def test_sample_files_lower_confidence(path: str) -> None:
    assert signals("github-pat", REALISTIC, path).sample_file
    assert score_confidence("github-pat", REALISTIC, path) < 0.95


def test_placeholder_in_a_test_file_is_very_low() -> None:
    score = score_confidence("generic-api-key", "changeme", "tests/fixtures/settings.py", 2.0)

    assert score == pytest.approx(0.6 * 0.3 * 0.7 * 0.7, abs=0.01)
    assert score >= MIN_CONFIDENCE


def test_low_entropy_only_counts_for_generic_rules() -> None:
    assert signals("generic-api-key", "abcabcabcabc", "a.py", entropy=1.6).low_entropy
    assert not signals("github-pat", "abcabcabcabc", "a.py", entropy=1.6).low_entropy


def test_entropy_is_measured_when_not_reported() -> None:
    assert signals("generic-api-key", "aabbaabbaabb", "a.py").low_entropy
    assert not signals("generic-api-key", REALISTIC, "a.py").low_entropy


def test_missing_secret_and_path_keep_the_rule_based_score() -> None:
    assert score_confidence("aws-access-token", None, None) == 0.95
    assert score_confidence("generic-api-key", None, None) == 0.6


def test_shannon_entropy() -> None:
    assert shannon_entropy("") == 0.0
    assert shannon_entropy("aaaa") == 0.0
    assert shannon_entropy("abcd") == pytest.approx(2.0)


def test_signals_never_carry_the_secret() -> None:
    found = signals("generic-api-key", REALISTIC, "src/app.py")

    assert REALISTIC not in repr(found)
