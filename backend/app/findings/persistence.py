"""Application service persisting normalized findings and their risk information."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.findings.models import NormalizedFinding
from backend.app.findings.verification import RemediationVerifier
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.finding_event import CODEOWNERS_ACTOR, FindingEvent, FindingEventType
from backend.app.models.secret import Secret
from backend.app.models.secret import SecretType as SecretModelType
from backend.app.repositories.finding_event_repository import FindingEventRepository
from backend.app.repositories.finding_repository import FindingRepository
from backend.app.repositories.secret_repository import SecretRepository
from backend.app.risk.models import RiskScoreResult

logger = logging.getLogger(__name__)

FindingWithRisk = tuple[NormalizedFinding, RiskScoreResult]


class PersistedFinding(BaseModel):
    """Identifiers of a stored finding. Contains no secret material."""

    model_config = ConfigDict(frozen=True)

    finding_id: UUID
    secret_id: UUID
    created: bool


class FindingPersistenceError(Exception):
    """Controlled error raised when findings cannot be persisted."""


def detection_fingerprint(finding: NormalizedFinding) -> str:
    """Create a deterministic identity for a detection."""
    parts = (
        finding.source,
        finding.location,
        finding.secret_type.value,
        finding.metadata.scanner_name,
        finding.metadata.detection_method,
    )
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def split_location(location: str) -> tuple[str | None, int | None]:
    """Split path:line into its parts."""
    path, sep, line = location.rpartition(":")
    if sep and path and line.isdigit():
        return path, int(line)
    return location, None


class FindingPersistenceService:
    def __init__(
        self,
        session: Session,
        source: FindingSource = FindingSource.GIT,
    ) -> None:
        self._session = session
        self._source = source
        self._secrets = SecretRepository(session)
        self._findings = FindingRepository(session)
        self._events = FindingEventRepository(session)

    def persist(
        self,
        finding: NormalizedFinding,
        risk: RiskScoreResult,
    ) -> PersistedFinding:
        return self.persist_many([(finding, risk)])[0]

    def persist_many(
        self,
        items: Iterable[FindingWithRisk],
        *,
        target_id: str | None = None,
        scan_id: UUID | None = None,
        verify: bool = False,
    ) -> list[PersistedFinding]:
        """Persist all findings in a single transaction.

        ``scan_id`` records the scan that detected them as each finding's ``last_scan_id``.
        With ``verify``, the items must be the complete results of that scan of
        ``target_id``: the target's other findings are then reconciled with them
        (remediation verification, #98) in the same transaction.
        """
        pairs = list(items)
        for pair in pairs:
            _validate_pair(pair)
        if verify and (target_id is None or scan_id is None):
            raise ValueError("verification needs target_id and scan_id")

        try:
            persisted = [
                self._persist_one(finding, risk, target_id, scan_id) for finding, risk in pairs
            ]
            self._record_presence(pairs, persisted)
            if verify:
                RemediationVerifier(self._session).reconcile(
                    target_id=target_id,
                    scan_id=scan_id,
                    detected=_detected(pairs, persisted),
                )
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.error("Finding persistence failed (%s)", type(exc).__name__)
            raise FindingPersistenceError("failed to persist findings") from None

        logger.info(
            "Persisted %d finding(s) (%d new)",
            len(persisted),
            sum(p.created for p in persisted),
        )
        return persisted

    def _persist_one(
        self,
        finding: NormalizedFinding,
        risk: RiskScoreResult,
        target_id: str | None = None,
        scan_id: UUID | None = None,
    ) -> PersistedFinding:
        secret = self._get_or_create_secret(finding)
        file_path, line_number = split_location(finding.location)
        severity = Severity(risk.severity.value)

        existing = self._find_existing(
            secret,
            finding.source,
            file_path,
            line_number,
        )
        if existing is not None:
            existing.confidence = finding.confidence
            existing.risk_score = risk.score
            existing.severity = severity
            if target_id is not None:
                existing.target_id = target_id
            if scan_id is not None:
                existing.last_scan_id = scan_id
            if existing.owner is None:
                self._assign_suggested_owner(existing, finding)
            _record_liveness(existing, finding)
            _record_context(existing, finding)
            self._session.flush()
            return PersistedFinding(
                finding_id=existing.id,
                secret_id=secret.id,
                created=False,
            )

        record = self._findings.add(
            Finding(
                secret_id=secret.id,
                target_id=target_id,
                last_scan_id=scan_id,
                source=self._source,
                repository=finding.source,
                file_path=file_path,
                line_number=line_number,
                confidence=finding.confidence,
                risk_score=risk.score,
                severity=severity,
                status=FindingStatus.DISCOVERED,
            )
        )
        self._assign_suggested_owner(record, finding)
        _record_liveness(record, finding)
        _record_context(record, finding)
        return PersistedFinding(
            finding_id=record.id,
            secret_id=secret.id,
            created=True,
        )

    def _record_presence(
        self, pairs: list[FindingWithRisk], persisted: list[PersistedFinding]
    ) -> None:
        """Set ``in_current_tree`` from all of a finding's detections in this batch.

        True if any detection is in the current tree, False if all are history-only, and
        unchanged when the scanner could not tell.
        """
        presence: dict[UUID, bool] = {}
        for (finding, _), stored in zip(pairs, persisted, strict=True):
            if finding.present_in_current_tree is None:
                continue
            presence[stored.finding_id] = (
                presence.get(stored.finding_id, False) or finding.present_in_current_tree
            )
        for finding_id, present in presence.items():
            record = self._session.get(Finding, finding_id)
            if record is not None:
                record.in_current_tree = present
        self._session.flush()

    def _assign_suggested_owner(self, record: Finding, finding: NormalizedFinding) -> None:
        """Give an unowned finding its CODEOWNERS owner, recorded in the audit trail."""
        if finding.suggested_owner is None or record.owner is not None:
            return
        record.owner = finding.suggested_owner
        self._events.add(
            FindingEvent(
                finding_id=record.id,
                event_type=FindingEventType.OWNER_CHANGED,
                from_owner=None,
                to_owner=finding.suggested_owner,
                actor=CODEOWNERS_ACTOR,
            )
        )

    def _get_or_create_secret(self, finding: NormalizedFinding) -> Secret:
        fingerprint = detection_fingerprint(finding)
        secret = self._secrets.get_by_fingerprint(fingerprint)
        if secret is not None:
            return secret
        return self._secrets.add(
            Secret(
                secret_type=SecretModelType(finding.secret_type.value),
                fingerprint=fingerprint,
            )
        )

    def _find_existing(
        self,
        secret: Secret,
        repository: str,
        file_path: str | None,
        line_number: int | None,
    ) -> Finding | None:
        for candidate in self._findings.list_by_secret(secret.id):
            if (
                candidate.repository == repository
                and candidate.file_path == file_path
                and candidate.line_number == line_number
            ):
                return candidate
        return None


def _record_liveness(record: Finding, finding: NormalizedFinding) -> None:
    """Keep the latest liveness check (#156); a scan that did not check changes nothing."""
    if finding.liveness is None:
        return
    record.liveness = finding.liveness
    record.liveness_checked_at = datetime.now(UTC)


def _record_context(record: Finding, finding: NormalizedFinding) -> None:
    """Store context analysis results. The earliest known commit is kept as the origin."""
    if finding.file_context is not None:
        record.file_context = finding.file_context.value
    if finding.value_fingerprint is not None:
        record.value_fingerprint = finding.value_fingerprint
    if finding.commit is None:
        return
    known = record.committed_at
    if known is not None and known.tzinfo is None:
        known = known.replace(tzinfo=UTC)  # SQLite returns naive datetimes
    if known is None or (finding.committed_at is not None and finding.committed_at < known):
        record.commit_sha = finding.commit
        record.commit_author = finding.commit_author
        record.committed_at = finding.committed_at


def _detected(
    pairs: list[FindingWithRisk],
    persisted: list[PersistedFinding],
) -> dict[UUID, bool]:
    """Finding ID -> whether any of its detections is in the current tree.

    Presence the scanner cannot tell (None) counts as in the current tree.
    """
    detected: dict[UUID, bool] = {}
    for (finding, _), stored in zip(pairs, persisted, strict=True):
        current = finding.present_in_current_tree is not False
        detected[stored.finding_id] = detected.get(stored.finding_id, False) or current
    return detected


def _validate_pair(pair: object) -> None:
    if (
        not isinstance(pair, tuple)
        or len(pair) != 2
        or not isinstance(pair[0], NormalizedFinding)
        or not isinstance(pair[1], RiskScoreResult)
    ):
        raise FindingPersistenceError("invalid finding data")


class SessionFindingRecorder:
    """Persists scan findings using a fresh database session."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        source: FindingSource = FindingSource.GIT,
    ) -> None:
        self._session_factory = session_factory
        self._source = source

    def record(
        self,
        items: Iterable[FindingWithRisk],
        *,
        target_id: str | None = None,
        scan_id: UUID | None = None,
        complete: bool = True,
        source: FindingSource | None = None,
    ) -> list[PersistedFinding]:
        """Persist a scan's findings.

        When the results of a scan of a target are ``complete`` (not cut short by the
        finding limit), the target's findings are also verified against them, even when
        the scan found nothing: that is when every remediation is confirmed.
        """
        pairs = list(items)
        verify = complete and target_id is not None and scan_id is not None
        if not pairs and not verify:
            return []

        try:
            session = self._session_factory()
        except Exception as exc:
            logger.error("Could not open a database session (%s)", type(exc).__name__)
            raise FindingPersistenceError("failed to persist findings") from None

        try:
            return FindingPersistenceService(
                session,
                source or self._source,
            ).persist_many(pairs, target_id=target_id, scan_id=scan_id, verify=verify)
        finally:
            session.close()
