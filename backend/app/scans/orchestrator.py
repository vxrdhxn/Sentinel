"""Application service coordinating Sentinel's scanning pipeline.

Scan request -> Scanner -> ScanResult -> FindingNormalizer -> NormalizedFinding
-> RiskScorer -> RiskScoreResult

For configured scans, scanner selection comes from a ``ScanConfiguration`` resolved
through a ``ScannerRegistry``:

RepositoryTarget + ScanConfiguration -> selected Scanner(s) -> ScanResult -> ...

The orchestrator contains no scanner-specific, persistence, API or risk-rule logic.
Its collaborators are injected so any implementation of the interfaces can be used.
"""

from __future__ import annotations

import logging
from contextlib import ExitStack
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from backend.app.analysis.context import is_high_impact
from backend.app.config import settings
from backend.app.findings.codeowners import format_owners, read_codeowners
from backend.app.findings.models import NormalizedFinding
from backend.app.findings.normalizer import FindingNormalizer
from backend.app.findings.persistence import split_location
from backend.app.models.finding import OWNER_MAX_LENGTH
from backend.app.risk.models import (
    ExposureLevel,
    RiskFindingInput,
    RiskScoreResult,
    RiskSecretType,
    RiskSource,
)
from backend.app.risk.scorer import RiskScorer
from backend.app.scanners.base import Scanner, ScannerError
from backend.app.scanners.models import ScanInput, ScanResult
from backend.app.scans.configuration import (
    ScanConfiguration,
    ScanConfigurationError,
    ScannerRegistry,
    build_scan_input,
    default_scanner_registry,
    for_target,
)
from backend.app.scans.remote import (
    RemoteCloneError,
    RemoteRepositoryCloner,
    UnsafeRepositoryURLError,
)
from backend.app.targets.models import RepositoryTarget
from backend.app.tracing import span

logger = logging.getLogger(__name__)


def _risk_source(target: RepositoryTarget) -> RiskSource:
    if target.is_kubernetes:
        return RiskSource.KUBERNETES
    return RiskSource.CLOUD if target.is_aws else RiskSource.GIT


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
    source: RiskSource = RiskSource.GIT
    findings: list[ScoredFinding] = Field(default_factory=list)
    # True when the finding limit cut the scan short, or the scanner could not read
    # everything it covers: results are incomplete, so a finding
    # missing from them may still be present.
    truncated: bool = False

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
        scanner: Scanner | None = None,
        normalizer: FindingNormalizerProtocol | None = None,
        scorer: RiskScorerProtocol | None = None,
        registry: ScannerRegistry | None = None,
        allowed_base_dirs: list[str | Path] | None = None,
        max_findings: int | None = None,
        cloner: RemoteRepositoryCloner | None = None,
        server_access: bool = True,
    ) -> None:
        """``server_access=False`` is for scans by people who do not run the server: no
        clusters, cloud accounts, folders on the server or private-repository token."""
        self._scanner = scanner
        self._server_access = server_access
        # Remote targets are cloned into a temporary directory for the scan (#101).
        self._cloner = cloner or RemoteRepositoryCloner.from_settings(use_token=server_access)
        self._normalizer = normalizer or FindingNormalizer()
        self._scorer = scorer or RiskScorer()
        self._registry = registry or default_scanner_registry()
        configured_dirs = (
            settings.scan_allowed_base_dirs.split(",")
            if allowed_base_dirs is None
            else allowed_base_dirs
        )
        self._allowed_base_dirs = tuple(
            Path(item).expanduser().resolve() for item in configured_dirs if str(item).strip()
        )
        self._max_findings = (
            settings.max_findings_per_scan if max_findings is None else max_findings
        )
        if self._max_findings < 1:
            raise ValueError("max_findings must be at least 1")

    def run(self, request: ScanRequest) -> ScanOrchestrationResult:
        """Run the scanner this orchestrator was constructed with."""
        if self._scanner is None:
            raise ScanOrchestrationError("no scanner configured")
        return self._scan(request, [self._scanner])

    def check_configuration(
        self,
        target: RepositoryTarget,
        configuration: ScanConfiguration,
    ) -> None:
        """Validate a configuration against a target without running anything.

        Raises ``ScanConfigurationError`` with a client-safe message.
        """
        configuration = for_target(target, configuration)
        build_scan_input(target, configuration)
        self._registry.check(configuration)
        self._validate_target_path(target)

    def run_configured(
        self,
        target: RepositoryTarget,
        configuration: ScanConfiguration,
        *,
        exposure: ExposureLevel = ExposureLevel.INTERNAL,
        high_impact_resource: bool = False,
    ) -> ScanOrchestrationResult:
        """Run every scanner selected by ``configuration`` against ``target``, in order."""
        try:
            configuration = for_target(target, configuration)
            scan_input = build_scan_input(target, configuration)
            selected = self._registry.select(configuration)
            self._validate_target_path(target)
        except ScanConfigurationError as exc:
            logger.error("Invalid scan configuration for target %s: %s", target.id, exc)
            raise ScanOrchestrationError("invalid scan configuration") from None
        except Exception as exc:
            logger.error("Scanner selection failed (%s)", type(exc).__name__)
            raise ScanOrchestrationError("scanner selection failed") from None

        request = ScanRequest(
            scan_input=scan_input,
            source=_risk_source(target),
            exposure=exposure,
            high_impact_resource=high_impact_resource,
        )
        logger.info(
            "Running scanner(s) %s for target %s",
            ", ".join(item.name for item in selected),
            target.id,
        )
        scanners = [item.scanner for item in selected]
        if target.is_local or not target.is_repository:
            return self._scan(request, scanners)
        return self._scan_remote(target, configuration, request, scanners)

    def _scan_remote(
        self,
        target: RepositoryTarget,
        configuration: ScanConfiguration,
        request: ScanRequest,
        scanners: list[Scanner],
    ) -> ScanOrchestrationResult:
        """Clone the target, scan the clone, delete it. The clone never outlives the scan."""
        try:
            with ExitStack() as clone:
                with span("scan.clone"):
                    path = clone.enter_context(
                        self._cloner.clone(
                            target.url,
                            branch=configuration.options.branch or target.default_branch,
                            all_branches=configuration.options.scan_history,
                        )
                    )
                scan_input = request.scan_input.model_copy(
                    update={"extra": {**request.scan_input.extra, "repository_path": str(path)}}
                )
                return self._scan(request.model_copy(update={"scan_input": scan_input}), scanners)
        except ScanOrchestrationError:
            raise
        except (UnsafeRepositoryURLError, RemoteCloneError) as exc:
            logger.warning("Repository clone for target %s failed: %s", target.id, exc)
            raise ScanOrchestrationError(str(exc)) from None
        except TimeoutError:
            logger.warning("Repository clone for target %s timed out", target.id)
            raise ScanOrchestrationError("repository clone timed out") from None
        except Exception as exc:
            logger.error(
                "Repository clone for target %s failed (%s)", target.id, type(exc).__name__
            )
            raise ScanOrchestrationError("repository clone failed") from None

    def _scan(self, request: ScanRequest, scanners: list[Scanner]) -> ScanOrchestrationResult:
        target_id = request.scan_input.target_id
        findings: list[ScoredFinding] = []
        truncated = False
        incomplete = False

        for scanner in scanners:
            if len(findings) >= self._max_findings:
                truncated = True  # the remaining scanners do not run
                break

            results = self._execute_scanner(scanner, request.scan_input)
            if getattr(scanner, "incomplete", False) is True:
                incomplete = True
            room = self._max_findings - len(findings)
            if len(results) > room:
                truncated = True
            findings.extend(self._process_result(result, request) for result in results[:room])

        findings = self._suggest_owners(request.scan_input, findings)

        if truncated:
            logger.warning(
                "Scan for target %s stopped at the limit of %d finding(s)",
                target_id,
                self._max_findings,
            )
        logger.info("Scan completed for target %s with %d finding(s)", target_id, len(findings))
        return ScanOrchestrationResult(
            target_id=target_id,
            source=request.source,
            findings=findings,
            truncated=truncated or incomplete,
        )

    @staticmethod
    def _suggest_owners(
        scan_input: ScanInput,
        findings: list[ScoredFinding],
    ) -> list[ScoredFinding]:
        """Attach owners from the repository's CODEOWNERS (#131). Never fails the scan."""
        repository = scan_input.extra.get("repository_path")
        if not findings or not repository:
            return findings
        try:
            codeowners = read_codeowners(Path(repository))
            if codeowners is None:
                return findings
            suggested = []
            for item in findings:
                path, _ = split_location(item.finding.location)
                owner = format_owners(codeowners.owners_for(path or ""), OWNER_MAX_LENGTH)
                if owner is not None:
                    item = item.model_copy(
                        update={
                            "finding": item.finding.model_copy(update={"suggested_owner": owner})
                        }
                    )
                suggested.append(item)
            return suggested
        except Exception as exc:
            logger.warning("CODEOWNERS lookup failed (%s)", type(exc).__name__)
            return findings

    def _validate_target_path(self, target: RepositoryTarget) -> None:
        if not self._server_access and (target.is_local or not target.is_repository):
            raise ScanConfigurationError("only remote repositories can be scanned")
        if not target.is_repository:
            return
        if not target.is_local:
            try:
                self._cloner.policy.check(target.url)
            except UnsafeRepositoryURLError as exc:
                raise ScanConfigurationError(str(exc)) from None
            return

        if not self._allowed_base_dirs:
            raise ScanConfigurationError("local scan paths are not configured")

        try:
            scan_input = build_scan_input(
                target,
                ScanConfiguration(target_id=target.id),
            )
            scan_path = Path(scan_input.extra["repository_path"]).expanduser().resolve()

            for base in self._allowed_base_dirs:
                try:
                    scan_path.relative_to(base)
                    return
                except ValueError:
                    continue
        except (OSError, RuntimeError, ValueError, KeyError):
            raise ScanConfigurationError("invalid local scan path") from None

        raise ScanConfigurationError("target is outside allowed scan directories")

    @staticmethod
    def _execute_scanner(scanner: Scanner, scan_input: ScanInput) -> list[ScanResult]:
        try:
            with span("scan.scanner", **{"sentinel.scanner": type(scanner).__name__}) as current:
                # Plugin scanners may return dicts of the ScanResult shape.
                results = [
                    item if isinstance(item, ScanResult) else ScanResult.model_validate(item)
                    for item in scanner.scan(scan_input)
                ]
                current.set_attribute("sentinel.scanner.result_count", len(results))
                return results
        except TimeoutError:
            logger.warning("Scanner timed out for target %s", scan_input.target_id)
            raise ScanOrchestrationError("scan timed out") from None
        except ScannerError as exc:
            logger.warning("Scan of target %s failed: %s", scan_input.target_id, exc)
            raise ScanOrchestrationError(str(exc)) from None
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
                    exposure=result.exposure or request.exposure,
                    source=request.source,
                    # The caller can mark the whole target high-impact; context analysis
                    # also marks findings in CI, infrastructure and deployment files.
                    high_impact_resource=request.high_impact_resource
                    or (finding.file_context is not None and is_high_impact(finding.file_context)),
                )
            )
        except Exception as exc:
            logger.error("Risk scoring failed (%s)", type(exc).__name__)
            raise ScanOrchestrationError("risk scoring failed") from None

        return ScoredFinding(finding=finding, risk=risk)
