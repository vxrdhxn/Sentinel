"""Remediation verification: reconcile a target's findings with a completed rescan (#98).

After a scan of a target completes, every finding of that target is compared with what
the scan detected. A detection belongs to a finding when persistence resolved it to that
finding's row, by detection fingerprint and location.

| Finding status         | Detected in current tree | Detected only in history | Not detected |
|------------------------|--------------------------|--------------------------|--------------|
| remediated             | reopened, regressed      | verified                 | verified     |
| discovered / confirmed | not_detected cleared     | not_detected cleared     | not_detected |
| false_positive         | unchanged                | unchanged                | unchanged    |

Gitleaks reads the whole Git history, so a secret deleted from the code is still detected.
Only a detection still in the current tree (HEAD) counts against a remediation; the
verification event notes when the secret remains in history. A detection whose presence
is unknown counts as present in the current tree.

Open findings never change status automatically. Every change is written to the
finding's audit trail as a ``verification_changed`` event with the scan as actor, in the
caller's transaction. The caller commits.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.finding import Finding, FindingStatus, VerificationStatus
from backend.app.models.finding_event import FindingEvent, FindingEventType
from backend.app.repositories.finding_event_repository import FindingEventRepository
from backend.app.repositories.finding_repository import FindingRepository

logger = logging.getLogger(__name__)

REOPEN_STATUS = FindingStatus.CONFIRMED
"""Status a regressed finding is reopened as: it was remediated, so it was a real secret."""

OPEN_STATUSES = frozenset({FindingStatus.DISCOVERED, FindingStatus.CONFIRMED})


def scan_actor(scan_id: UUID) -> str:
    """Actor recorded on events written by a scan."""
    return f"scan:{scan_id}"


@dataclass(frozen=True)
class VerificationOutcome:
    """How many findings each kind of automatic change touched."""

    verified: int = 0
    regressed: int = 0
    not_detected: int = 0
    redetected: int = 0


class RemediationVerifier:
    def __init__(
        self,
        session: Session,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._findings = FindingRepository(session)
        self._events = FindingEventRepository(session)
        self._clock = clock or (lambda: datetime.now(UTC))

    def reconcile(
        self,
        *,
        target_id: str,
        scan_id: UUID,
        detected: Mapping[UUID, bool],
    ) -> VerificationOutcome:
        """Apply a completed scan's results to the target's findings.

        ``detected`` maps the ID of every finding the scan detected to whether the secret
        is in the current tree (``False``: only in history).
        """
        now = self._clock()
        counts = {"verified": 0, "regressed": 0, "not_detected": 0, "redetected": 0}

        for finding in self._findings.list_by_target_for_update(target_id):
            change = _decide(finding, detected)
            if change is None:
                continue
            kind, verification, status, comment = change
            self._apply(finding, scan_id, now, verification, status, comment.format(scan=scan_id))
            counts[kind] += 1

        outcome = VerificationOutcome(**counts)
        logger.info(
            "Verification for target %s by scan %s: %d verified, %d regressed, "
            "%d not detected, %d detected again",
            target_id,
            scan_id,
            outcome.verified,
            outcome.regressed,
            outcome.not_detected,
            outcome.redetected,
        )
        return outcome

    def _apply(
        self,
        finding: Finding,
        scan_id: UUID,
        now: datetime,
        verification: VerificationStatus | None,
        status: FindingStatus | None,
        comment: str,
    ) -> None:
        event = FindingEvent(
            finding_id=finding.id,
            event_type=FindingEventType.VERIFICATION_CHANGED,
            from_verification=finding.verification_status,
            to_verification=verification,
            actor=scan_actor(scan_id),
            comment=comment,
            created_at=now,
        )
        if status is not None:
            event.from_status = finding.status
            event.to_status = status
            finding.status = status

        finding.verification_status = verification
        finding.verification_scan_id = scan_id if verification is not None else None
        finding.verification_updated_at = now if verification is not None else None
        self._events.add(event)


_Change = tuple[str, VerificationStatus | None, FindingStatus | None, str]


def _decide(finding: Finding, detected: Mapping[UUID, bool]) -> _Change | None:
    """The change a scan makes to one finding, or None. ``{scan}`` is filled in later."""
    seen = finding.id in detected
    in_current_tree = detected.get(finding.id, False)

    if finding.status == FindingStatus.REMEDIATED:
        if in_current_tree:
            return (
                "regressed",
                VerificationStatus.REGRESSED,
                REOPEN_STATUS,
                f"Detected again by scan {{scan}} after remediation; reopened as "
                f"{REOPEN_STATUS.value}.",
            )
        if finding.verification_status == VerificationStatus.VERIFIED:
            return None
        if seen:
            return (
                "verified",
                VerificationStatus.VERIFIED,
                None,
                "Remediation verified by scan {scan}: no longer in the current tree. The "
                "secret is still in Git history; make sure it has been rotated.",
            )
        return (
            "verified",
            VerificationStatus.VERIFIED,
            None,
            "Remediation verified by scan {scan}: not detected.",
        )

    if finding.status in OPEN_STATUSES:
        if seen and finding.verification_status == VerificationStatus.NOT_DETECTED:
            return ("redetected", None, None, "Detected again by scan {scan}.")
        if not seen and finding.verification_status != VerificationStatus.NOT_DETECTED:
            return (
                "not_detected",
                VerificationStatus.NOT_DETECTED,
                None,
                "Not detected by scan {scan}. Status unchanged: mark the finding "
                "remediated if it was fixed.",
            )
    return None
