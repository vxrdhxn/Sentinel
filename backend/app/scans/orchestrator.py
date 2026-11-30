"""Application service coordinating Sentinel's scanning pipeline.

Scan request -> Scanner -> ScanResult -> FindingNormalizer -> NormalizedFinding
-> RiskScorer -> RiskScoreResult

The orchestrator contains no scanner-specific, persistence, API or risk-rule logic.
Its collaborators are injected so any implementation of the interfaces can be used.
"""

from __future__ import annotations

import logging
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from backend.app.findings.models import NormalizedFinding
from backend.app.findings.normalizer import FindingNormalizer
from backend.app.risk.models import (
    ExposureLevel,
    RiskFindingInput,
    RiskScoreResult,
    RiskSecretType,
    RiskSource,
)
from backend.app.risk.scorer import RiskScorer
from backend.app.scanners.base import Scanner
from backend.app.scanners.models import ScanInput, ScanResult

logger = logging.getLogger(__name__)


class FindingNormalizerProtocol(Protocol):
    def normalize(self, result: ScanResult) -> NormalizedFinding: ...


class RiskScorerProtocol(Protocol):
    def score(self, finding: RiskFindingInput) -> RiskScoreResult: ...


class ScanRequest(BaseModel):
    """Input to a single orchestrated scan.

    Risk context (source, exposure, resource impact) describes the scan target and
    cannot be derived from individual detections, so it is supplied by the caller.
    """

    model_config = ConfigDict(frozen=True)

    scan_input: ScanInput
    source: RiskSource = RiskSource.GIT
    exposure: ExposureLevel = ExposureLevel.INTERNAL
    high_impact_resource: bool = False


class ScoredFinding(BaseModel):
    """A normalized finding together with its calculated risk."""

    model_config = ConfigDict(frozen=True)

    finding: NormalizedFinding
    risk: RiskScoreResult


class ScanOrchestrationResult(BaseModel):
    """Outcome of an orchestrated scan. Never contains plaintext secret material."""

    model_config = ConfigDict(frozen=True)

    target_id: str
    findings: list[ScoredFinding] = Field(default_factory=list)

    @property
    def finding_count(self) -> int:
        return len(self.findings)


class ScanOrchestrationError(Exception):
    """Controlled application-level error raised when an orchestrated scan fails.

    Messages are generic by design: they never include scanner output, repository
    contents or secret values.
    """


class ScanOrchestrator:
    def __init__(
        self,
        scanner: Scanner,
        normalizer: FindingNormalizerProtocol | None = None,
        scorer: RiskScorerProtocol | None = None,
    ) -> None:
        self._scanner = scanner
        self._normalizer = normalizer or FindingNormalizer()
        self._scorer = scorer or RiskScorer()

    def run(self, request: ScanRequest) -> ScanOrchestrationResult:
        target_id = request.scan_input.target_id
        results = self._execute_scanner(request.scan_input)

        findings = [self._process_result(result, request) for result in results]

        logger.info("Scan completed for target %s with %d finding(s)", target_id, len(findings))
        return ScanOrchestrationResult(target_id=target_id, findings=findings)

    def _execute_scanner(self, scan_input: ScanInput) -> list[ScanResult]:
        try:
            return list(self._scanner.scan(scan_input))
        except Exception as exc:
            # Log only the exception type: messages may carry scanner output or paths.
            logger.error(
                "Scanner execution failed for target %s (%s)",
                scan_input.target_id,
                type(exc).__name__,
            )
            raise ScanOrchestrationError("scanner execution failed") from None

    def _process_result(self, result: ScanResult, request: ScanRequest) -> ScoredFinding:
        try:
            finding = self._normalizer.normalize(result)
        except Exception as exc:
            logger.error("Finding normalization failed (%s)", type(exc).__name__)
            raise ScanOrchestrationError("finding normalization failed") from None

        try:
            risk = self._scorer.score(
                RiskFindingInput(
                    secret_type=RiskSecretType(finding.secret_type.value),
                    confidence=finding.confidence,
                    exposure=request.exposure,
                    source=request.source,
                    high_impact_resource=request.high_impact_resource,
                )
            )
        except Exception as exc:
            logger.error("Risk scoring failed (%s)", type(exc).__name__)
            raise ScanOrchestrationError("risk scoring failed") from None

        return ScoredFinding(finding=finding, risk=risk)
