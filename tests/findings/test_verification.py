"""Remediation verification on rescan (#98).

Drives the real path: FindingPersistenceService.persist_many(..., verify=True) persists a
scan's detections and reconciles the target's findings in one transaction. In-memory
SQLite, so no PostgreSQL instance is needed (it does not enforce foreign keys, so scan
and target IDs need no rows).
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.findings.persistence import (
    FindingPersistenceService,
    SessionFindingRecorder,
)
from backend.app.findings.service import FindingService
from backend.app.findings.verification import REOPEN_STATUS, scan_actor
from backend.app.models.base import Base
from backend.app.models.finding import Finding, FindingStatus, VerificationStatus
from backend.app.models.finding_event import FindingEvent, FindingEventType
from backend.app.risk.models import RiskBreakdown, RiskScoreResult, RiskSeverity
from backend.app.scanners.models import ScannerMetadata

TARGET = "payments"


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as db:
        yield db


def detection(location: str = "config.py:3", *, current: bool | None = True) -> NormalizedFinding:
    return NormalizedFinding(
        secret_type=SecretType.CLOUD_CREDENTIAL,
        source="org/payments",
        location=location,
        confidence=1.0,
        metadata=ScannerMetadata(scanner_name="gitleaks", detection_method="aws-access-token"),
        present_in_current_tree=current,
    )


RISK = RiskScoreResult(
    score=60.0,
    severity=RiskSeverity.HIGH,
    breakdown=RiskBreakdown(
        secret_type=30.0, confidence=20.0, exposure=10.0, source=0.0, resource_impact=0.0
    ),
)


def rescan(session: Session, *detections: NormalizedFinding, target: str = TARGET) -> UUID:
    """Record a complete scan of the target with these detections. Returns the scan ID."""
    scan_id = uuid4()
    FindingPersistenceService(session).persist_many(
        [(item, RISK) for item in detections], target_id=target, scan_id=scan_id, verify=True
    )
    return scan_id


def first_scan(session: Session, status: FindingStatus, location: str = "config.py:3") -> UUID:
    """A finding detected by an earlier scan, then moved to ``status`` by a user."""
    rescan(session, detection(location))
    finding = session.scalars(select(Finding).where(Finding.file_path == location[:-2])).one()
    if status != FindingStatus.DISCOVERED:
        FindingService(session).change_status(finding.id, status, actor="alice@example.com")
    return finding.id


def events(session: Session, finding_id: UUID) -> list[FindingEvent]:
    stmt = (
        select(FindingEvent)
        .where(FindingEvent.finding_id == finding_id)
        .where(FindingEvent.event_type == FindingEventType.VERIFICATION_CHANGED)
        .order_by(FindingEvent.created_at)
    )
    return list(session.scalars(stmt))


# --- Remediated findings ------------------------------------------------------------------


def test_remediated_finding_no_longer_detected_is_verified(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    scan_id = rescan(session)

    finding = session.get(Finding, finding_id)
    assert finding.status == FindingStatus.REMEDIATED
    assert finding.verification_status == VerificationStatus.VERIFIED
    assert finding.verification_scan_id == scan_id
    assert finding.verification_updated_at is not None

    [event] = events(session, finding_id)
    assert event.actor == scan_actor(scan_id) == f"scan:{scan_id}"
    assert (event.from_verification, event.to_verification) == (None, "verified")
    assert event.from_status is None and event.to_status is None
    assert "not detected" in event.comment


def test_remediated_finding_detected_again_is_reopened_and_flagged(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    scan_id = rescan(session, detection())

    finding = session.get(Finding, finding_id)
    assert finding.status == REOPEN_STATUS == FindingStatus.CONFIRMED
    assert finding.verification_status == VerificationStatus.REGRESSED
    assert finding.verification_scan_id == scan_id

    [event] = events(session, finding_id)
    assert (event.from_status, event.to_status) == ("remediated", "confirmed")
    assert (event.from_verification, event.to_verification) == (None, "regressed")
    assert event.actor == scan_actor(scan_id)


def test_remediated_secret_left_only_in_history_is_verified_with_a_warning(
    session: Session,
) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    rescan(session, detection(current=False))

    finding = session.get(Finding, finding_id)
    assert finding.status == FindingStatus.REMEDIATED
    assert finding.verification_status == VerificationStatus.VERIFIED
    [event] = events(session, finding_id)
    assert "still in Git history" in event.comment


def test_unknown_presence_counts_as_current_tree(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    rescan(session, detection(current=None))

    assert session.get(Finding, finding_id).verification_status == VerificationStatus.REGRESSED


def test_any_current_detection_of_a_finding_wins(session: Session) -> None:
    # The same line found in two commits: one only in history, one still at HEAD.
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    rescan(session, detection(current=False), detection(current=True))

    assert session.get(Finding, finding_id).status == FindingStatus.CONFIRMED


def test_verified_finding_is_not_verified_again(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)
    first = rescan(session)

    rescan(session)

    assert session.get(Finding, finding_id).verification_scan_id == first
    assert len(events(session, finding_id)) == 1


def test_verified_finding_that_reappears_regresses(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)
    rescan(session)

    rescan(session, detection())

    finding = session.get(Finding, finding_id)
    assert finding.status == FindingStatus.CONFIRMED
    assert [(e.from_verification, e.to_verification) for e in events(session, finding_id)] == [
        (None, "verified"),
        ("verified", "regressed"),
    ]


# --- Open and dismissed findings ---------------------------------------------------------


@pytest.mark.parametrize("status", [FindingStatus.DISCOVERED, FindingStatus.CONFIRMED])
def test_open_finding_no_longer_detected_is_flagged_without_status_change(
    session: Session, status: FindingStatus
) -> None:
    finding_id = first_scan(session, status)

    scan_id = rescan(session)

    finding = session.get(Finding, finding_id)
    assert finding.status == status
    assert finding.verification_status == VerificationStatus.NOT_DETECTED
    [event] = events(session, finding_id)
    assert event.to_verification == "not_detected"
    assert event.to_status is None
    assert event.actor == scan_actor(scan_id)


def test_not_detected_flag_is_recorded_once_and_cleared_when_detected_again(
    session: Session,
) -> None:
    finding_id = first_scan(session, FindingStatus.CONFIRMED)
    rescan(session)
    rescan(session)  # still missing: no second event

    rescan(session, detection())

    finding = session.get(Finding, finding_id)
    assert finding.status == FindingStatus.CONFIRMED
    assert finding.verification_status is None
    assert finding.verification_scan_id is None
    assert [(e.from_verification, e.to_verification) for e in events(session, finding_id)] == [
        (None, "not_detected"),
        ("not_detected", None),
    ]


@pytest.mark.parametrize("status", [FindingStatus.DISCOVERED, FindingStatus.CONFIRMED])
def test_open_finding_still_detected_is_unchanged(session: Session, status: FindingStatus) -> None:
    finding_id = first_scan(session, status)

    rescan(session, detection())

    finding = session.get(Finding, finding_id)
    assert finding.status == status
    assert finding.verification_status is None
    assert events(session, finding_id) == []


@pytest.mark.parametrize("detected", [True, False])
def test_false_positive_is_never_changed(session: Session, detected: bool) -> None:
    finding_id = first_scan(session, FindingStatus.FALSE_POSITIVE)

    rescan(session, *([detection()] if detected else []))

    finding = session.get(Finding, finding_id)
    assert finding.status == FindingStatus.FALSE_POSITIVE
    assert finding.verification_status is None
    assert events(session, finding_id) == []


def test_other_targets_are_not_touched(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)

    rescan(session, target="other-target")

    assert session.get(Finding, finding_id).verification_status is None


def test_new_findings_need_no_verification(session: Session) -> None:
    rescan(session, detection("a.py:1"), detection("b.py:2"))

    assert session.scalars(select(FindingEvent)).all() == []


def test_mixed_rescan_handles_each_finding(session: Session) -> None:
    gone = first_scan(session, FindingStatus.REMEDIATED, "gone.py:1")
    back = first_scan(session, FindingStatus.REMEDIATED, "back.py:2")
    open_ = first_scan(session, FindingStatus.CONFIRMED, "open.py:3")

    rescan(session, detection("back.py:2"), detection("open.py:3"))

    statuses = {
        finding.id: (finding.status, finding.verification_status)
        for finding in session.scalars(select(Finding))
    }
    assert statuses[gone] == (FindingStatus.REMEDIATED, VerificationStatus.VERIFIED)
    assert statuses[back] == (FindingStatus.CONFIRMED, VerificationStatus.REGRESSED)
    assert statuses[open_] == (FindingStatus.CONFIRMED, None)


# --- Interaction with manual changes and the recorder ------------------------------------


def test_manual_status_change_clears_verification(session: Session) -> None:
    finding_id = first_scan(session, FindingStatus.REMEDIATED)
    rescan(session, detection())  # regressed, reopened as confirmed

    FindingService(session).change_status(
        finding_id, FindingStatus.REMEDIATED, actor="alice@example.com"
    )

    finding = session.get(Finding, finding_id)
    assert finding.verification_status is None
    assert finding.verification_scan_id is None
    status_event = session.scalars(
        select(FindingEvent)
        .where(FindingEvent.finding_id == finding_id)
        .where(FindingEvent.event_type == FindingEventType.STATUS_CHANGED)
        .where(FindingEvent.from_status == FindingStatus.CONFIRMED)
    ).one()
    assert (status_event.from_verification, status_event.to_verification) == ("regressed", None)

    # Remediated again: the next rescan verifies it afresh.
    rescan(session)
    assert session.get(Finding, finding_id).verification_status == VerificationStatus.VERIFIED


def test_recorder_verifies_even_when_the_scan_finds_nothing(engine) -> None:
    with Session(engine) as db:
        finding_id = first_scan(db, FindingStatus.REMEDIATED)
    recorder = SessionFindingRecorder(lambda: Session(engine))

    assert recorder.record([], target_id=TARGET, scan_id=uuid4()) == []

    with Session(engine) as db:
        assert db.get(Finding, finding_id).verification_status == VerificationStatus.VERIFIED


def test_recorder_skips_verification_for_incomplete_results(engine) -> None:
    with Session(engine) as db:
        finding_id = first_scan(db, FindingStatus.REMEDIATED)
    recorder = SessionFindingRecorder(lambda: Session(engine))

    recorder.record([], target_id=TARGET, scan_id=uuid4(), complete=False)

    with Session(engine) as db:
        assert db.get(Finding, finding_id).verification_status is None


def test_recorder_skips_verification_without_a_target(engine) -> None:
    with Session(engine) as db:
        finding_id = first_scan(db, FindingStatus.REMEDIATED)

    SessionFindingRecorder(lambda: Session(engine)).record([], scan_id=uuid4())

    with Session(engine) as db:
        assert db.get(Finding, finding_id).verification_status is None


def test_verify_needs_target_and_scan(session: Session) -> None:
    with pytest.raises(ValueError, match="needs target_id and scan_id"):
        FindingPersistenceService(session).persist_many([], target_id=TARGET, verify=True)
