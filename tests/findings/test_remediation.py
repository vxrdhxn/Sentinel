"""Remediation guidance (#129)."""

import pytest

from backend.app.findings.remediation import GUIDES, remediation_for
from backend.app.models.finding import FindingStatus, VerificationStatus
from backend.app.models.secret import SecretType


@pytest.mark.parametrize("secret_type", list(SecretType))
def test_every_secret_type_has_a_guide(secret_type: SecretType) -> None:
    guide = remediation_for(secret_type, status=FindingStatus.DISCOVERED, verification_status=None)

    assert guide.secret_type is secret_type
    assert guide.title and guide.summary
    assert len(guide.steps) >= 4


@pytest.mark.parametrize("secret_type", [t for t in SecretType if t is not SecretType.UNKNOWN])
def test_revoking_comes_before_removing_from_code(secret_type: SecretType) -> None:
    steps = GUIDES[secret_type].steps

    first = steps[0].lower()
    assert any(
        word in first for word in ("revoke", "deactivate", "change", "invalidate", "generate")
    )
    assert any("history" in step for step in steps[2:])


def test_regression_adds_a_first_step() -> None:
    guide = remediation_for(
        SecretType.API_KEY,
        status=FindingStatus.DISCOVERED,
        verification_status=VerificationStatus.REGRESSED,
    )

    assert "detected again" in guide.steps[0]
    assert guide.steps[1:] == GUIDES[SecretType.API_KEY].steps


def test_remediated_finding_needs_no_more_work() -> None:
    guide = remediation_for(
        SecretType.CLOUD_CREDENTIAL,
        status=FindingStatus.REMEDIATED,
        verification_status=VerificationStatus.VERIFIED,
    )

    assert len(guide.steps) == 1
    assert "remediated" in guide.steps[0]


def test_guides_are_not_mutated_by_adaptation() -> None:
    before = list(GUIDES[SecretType.API_KEY].steps)

    remediation_for(
        SecretType.API_KEY,
        status=FindingStatus.DISCOVERED,
        verification_status=VerificationStatus.REGRESSED,
    )

    assert GUIDES[SecretType.API_KEY].steps == before
