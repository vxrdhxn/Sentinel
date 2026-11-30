"""Application service persisting normalized findings and their risk information.

NormalizedFinding + RiskScoreResult -> FindingPersistenceService -> repositories -> DB

The service translates domain objects into the SQLAlchemy models through the existing
repository layer. It contains no scanning, classification or risk-scoring logic, and it
owns the transaction boundary for each persistence call.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterable
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.findings.models import NormalizedFinding
from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.secret import Secret
from backend.app.models.secret import SecretType as SecretModelType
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
    """Controlled error raised when findings cannot be persisted.

    Messages are generic: database details and finding data are never included.
    """


def detection_fingerprint(finding: NormalizedFinding) -> str:
    """Deterministic identity of a detection, used to de-duplicate secrets.

    Scanner results deliberately carry no secret value, so the fingerprint is derived
    from where and how the secret was detected. It is a SHA-256 digest, so the stored
    value reveals nothing about the finding's contents.
    """
    parts = (
        finding.source,
        finding.location,
        finding.secret_type.value,
        finding.metadata.scanner_name,
        finding.metadata.detection_method,
    )
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def split_location(location: str) -> tuple[str | None, int | None]:
    """Split ``path:line`` into its parts; locations without a line keep the full path."""
    path, sep, line = location.rpartition(":")
    if sep and path and line.isdigit():
        return path, int(line)
    return location, None


class FindingPersistenceService:
    def __init__(self, session: Session, source: FindingSource = FindingSource.GIT) -> None:
        self._session = session
        self._source = source
        self._secrets = SecretRepository(session)
        self._findings = FindingRepository(session)

    def persist(self, finding: NormalizedFinding, risk: RiskScoreResult) -> PersistedFinding:
        return self.persist_many([(finding, risk)])[0]

    def persist_many(self, items: Iterable[FindingWithRisk]) -> list[PersistedFinding]:
        """Persist all findings in a single transaction: either all are stored or none."""
        pairs = list(items)
        for pair in pairs:
            _validate_pair(pair)

        try:
            persisted = [self._persist_one(finding, risk) for finding, risk in pairs]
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

    def _persist_one(self, finding: NormalizedFinding, risk: RiskScoreResult) -> PersistedFinding:
        secret = self._get_or_create_secret(finding)
        file_path, line_number = split_location(finding.location)
        severity = Severity(risk.severity.value)

        existing = self._find_existing(secret, finding.source, file_path, line_number)
        if existing is not None:
            existing.confidence = finding.confidence
            existing.risk_score = risk.score
            existing.severity = severity
            self._session.flush()
            return PersistedFinding(finding_id=existing.id, secret_id=secret.id, created=False)

        record = self._findings.add(
            Finding(
                secret_id=secret.id,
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
        return PersistedFinding(finding_id=record.id, secret_id=secret.id, created=True)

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


def _validate_pair(pair: object) -> None:
    if (
        not isinstance(pair, tuple)
        or len(pair) != 2
        or not isinstance(pair[0], NormalizedFinding)
        or not isinstance(pair[1], RiskScoreResult)
    ):
        raise FindingPersistenceError("invalid finding data")


class SessionFindingRecorder:
    """Persists scan findings, opening a fresh session for each call.

    Scans run outside the request that started them, so they cannot reuse a
    request-scoped session; ``session_factory`` (e.g. ``SessionLocal``) provides one.
    """

    def __init__(
        self,
        session_factory: Callable[[], Session],
        source: FindingSource = FindingSource.GIT,
    ) -> None:
        self._session_factory = session_factory
        self._source = source

    def record(self, items: Iterable[FindingWithRisk]) -> list[PersistedFinding]:
        pairs = list(items)
        if not pairs:
            return []
        try:
            session = self._session_factory()
        except Exception as exc:
            logger.error("Could not open a database session (%s)", type(exc).__name__)
            raise FindingPersistenceError("failed to persist findings") from None
        try:
            return FindingPersistenceService(session, self._source).persist_many(pairs)
        finally:
            session.close()
