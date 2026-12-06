"""How to fix a finding: remediation guidance by secret type (#129).

The guidance is static and deterministic, so it can be reviewed like code. Every guide
follows the same order, because the order matters:

1. Revoke or rotate the credential. Removing it from the code does not help: it is
   already in the Git history and in every clone.
2. Check whether it was used while exposed.
3. Remove it from the code, and from the history when the repository is shared.
4. Prevent it from happening again.

A few steps depend on the finding itself: a regression, or a finding that is already
remediated.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from backend.app.models.finding import FindingStatus, VerificationStatus
from backend.app.models.secret import SecretType


class RemediationGuide(BaseModel):
    model_config = ConfigDict(frozen=True)

    secret_type: SecretType
    title: str
    summary: str
    steps: list[str]


_REMOVE_FROM_CODE = (
    "Remove the value from the code and load it at runtime instead, from an environment "
    "variable or a secrets manager."
)
_REWRITE_HISTORY = (
    "The value stays in the Git history after it is deleted. If the repository is shared, "
    "rewrite the history (for example with git filter-repo) and ask everyone to re-clone; "
    "this does not replace revoking the credential."
)
_PREVENT = (
    "Enable secret scanning before commits (for example the Gitleaks pre-commit hook) and "
    "in CI, so the next leak is caught before it is pushed."
)


def _guide(
    secret_type: SecretType,
    title: str,
    summary: str,
    revoke: str,
    investigate: str,
) -> RemediationGuide:
    return RemediationGuide(
        secret_type=secret_type,
        title=title,
        summary=summary,
        steps=[revoke, investigate, _REMOVE_FROM_CODE, _REWRITE_HISTORY, _PREVENT],
    )


GUIDES: dict[SecretType, RemediationGuide] = {
    guide.secret_type: guide
    for guide in (
        _guide(
            SecretType.API_KEY,
            "Rotate the API key",
            "An API key in the code lets anyone with the repository call the service as you.",
            "Revoke the key in the provider's console and issue a new one with the smallest "
            "scope that works.",
            "Review the provider's usage logs for calls made with the old key.",
        ),
        _guide(
            SecretType.ACCESS_TOKEN,
            "Revoke the access token",
            "An access token grants the permissions of the account or app that created it.",
            "Revoke the token where it was issued (for example GitHub, GitLab or Slack "
            "settings) and create a replacement with only the scopes it needs and an expiry.",
            "Check the account's audit log for actions taken with the token.",
        ),
        _guide(
            SecretType.CLOUD_CREDENTIAL,
            "Deactivate the cloud credential",
            "Cloud credentials can reach infrastructure and data directly; treat this as an "
            "incident.",
            "Deactivate and delete the access key in the cloud provider (for example IAM), "
            "then issue a new one, or better, switch to short-lived role credentials.",
            "Review the provider's audit trail (for example CloudTrail) for activity with the "
            "key: new users, keys, instances or data access.",
        ),
        _guide(
            SecretType.PRIVATE_KEY,
            "Replace the private key",
            "Whoever has a private key can impersonate its owner or decrypt what it protects.",
            "Generate a new key pair, install the new public key, and remove the old public "
            "key everywhere it is trusted (servers' authorized_keys, deploy keys, certificates "
            "to revoke).",
            "Check access logs of the systems that trusted the key.",
        ),
        _guide(
            SecretType.DATABASE_CREDENTIAL,
            "Change the database password",
            "Database credentials give direct access to the data, bypassing the application.",
            "Change the database user's password (or create a new user and drop the old one) "
            "and update every application that uses it.",
            "Review the database's connection and query logs for unexpected clients.",
        ),
        _guide(
            SecretType.AUTH_TOKEN,
            "Invalidate the authentication token",
            "An authentication token or signing secret lets someone act as a user or forge "
            "sessions.",
            "Invalidate the token or rotate the signing secret, which signs out existing "
            "sessions, and issue new credentials.",
            "Check for sessions or requests made with the old token.",
        ),
        _guide(
            SecretType.GENERIC_CREDENTIAL,
            "Rotate the credential",
            "A password or key in the code is readable by everyone with repository access.",
            "Find what the credential protects, change it there, and update the systems that "
            "use it.",
            "Check that system's logs for use of the old credential.",
        ),
        _guide(
            SecretType.UNKNOWN,
            "Review and rotate if real",
            "Sentinel could not tell what kind of secret this is.",
            "Open the file and work out what the value is. If it is a real credential, revoke "
            "or rotate it where it was issued; if not, mark the finding as a false positive.",
            "If it was real, check the logs of the system it belongs to for its use.",
        ),
    )
}


def remediation_for(
    secret_type: SecretType,
    *,
    status: FindingStatus,
    verification_status: VerificationStatus | None,
) -> RemediationGuide:
    """The guide for ``secret_type``, adapted to where the finding stands."""
    guide = GUIDES[secret_type]
    steps = list(guide.steps)
    if verification_status is VerificationStatus.REGRESSED:
        steps.insert(
            0,
            "This secret was remediated, then detected again. Make sure the new value was not "
            "committed too, and find how it came back (a revert, an old branch, a copied file).",
        )
    if status is FindingStatus.REMEDIATED:
        steps = [
            "This finding is remediated. If the credential was rotated and removed, nothing "
            "else is needed; a rescan confirms it is gone from the current code.",
        ]
    return guide.model_copy(update={"steps": steps})
