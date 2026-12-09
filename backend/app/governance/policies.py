"""Governance policies: rules that findings from every source must meet.

Sentinel finds secrets in Git repositories, Kubernetes clusters and (later) cloud
accounts. Governance asks the same questions of all of them, so a team can see where it
stands across its whole estate:

- ``remediation_sla``: open findings of at least a severity are fixed within N days;
- ``ownership_required``: open findings get an owner within N days;
- ``no_active_credentials``: no open finding is a credential its provider still accepts;
- ``no_reused_credentials``: the same secret value is not open in several sources (for
  example a Kubernetes Secret whose value also leaked in Git) or several targets.

A policy can be limited to some sources. Evaluation is read-only and runs on demand.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy import ColumnElement, and_, distinct, func, select
from sqlalchemy.orm import Session

from backend.app.models.finding import Finding, FindingSource, FindingStatus, Severity
from backend.app.models.governance_policy import GovernancePolicy
from backend.app.scanners.models import Liveness

OPEN_STATUSES = (FindingStatus.DISCOVERED.value, FindingStatus.CONFIRMED.value)
SEVERITY_ORDER = (Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL)
MAX_SAMPLE = 20


class PolicyKind(StrEnum):
    REMEDIATION_SLA = "remediation_sla"
    OWNERSHIP_REQUIRED = "ownership_required"
    NO_ACTIVE_CREDENTIALS = "no_active_credentials"
    NO_REUSED_CREDENTIALS = "no_reused_credentials"


class RemediationSlaParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[PolicyKind.REMEDIATION_SLA] = PolicyKind.REMEDIATION_SLA
    severity: Severity = Severity.HIGH
    """Findings of this severity or above are covered."""
    days: int = Field(default=7, ge=1, le=365)


class OwnershipRequiredParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[PolicyKind.OWNERSHIP_REQUIRED] = PolicyKind.OWNERSHIP_REQUIRED
    days: int = Field(default=2, ge=0, le=365)


class NoActiveCredentialsParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[PolicyKind.NO_ACTIVE_CREDENTIALS] = PolicyKind.NO_ACTIVE_CREDENTIALS


class NoReusedCredentialsParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[PolicyKind.NO_REUSED_CREDENTIALS] = PolicyKind.NO_REUSED_CREDENTIALS
    across: Literal["sources", "targets"] = "sources"
    """Violated when one value is open in several sources, or in several targets."""


PolicyParams = (
    RemediationSlaParams
    | OwnershipRequiredParams
    | NoActiveCredentialsParams
    | NoReusedCredentialsParams
)
_PARAMS: TypeAdapter[PolicyParams] = TypeAdapter(PolicyParams, config=ConfigDict(defer_build=True))


def parse_params(kind: str, params: dict[str, Any]) -> PolicyParams:
    """Validate a policy's parameters for its kind; ``ValueError`` if they do not fit."""
    return _PARAMS.validate_python({**params, "kind": kind})


def describe(params: PolicyParams) -> str:
    """What the policy requires, in a sentence."""
    if isinstance(params, RemediationSlaParams):
        return (
            f"Open findings of {params.severity.value} severity or above are fixed within "
            f"{params.days} day{'s' if params.days != 1 else ''}."
        )
    if isinstance(params, OwnershipRequiredParams):
        return "Every open finding has an owner" + (
            f" within {params.days} day{'s' if params.days != 1 else ''}." if params.days else "."
        )
    if isinstance(params, NoActiveCredentialsParams):
        return "No open finding is a credential its provider still accepts."
    return "The same secret value is not open in more than one " + (
        "source (Git, Kubernetes, cloud, CI/CD)." if params.across == "sources" else "target."
    )


RECOMMENDED: tuple[tuple[str, PolicyParams], ...] = (
    (
        "Critical findings fixed within 2 days",
        RemediationSlaParams(severity=Severity.CRITICAL, days=2),
    ),
    ("High findings fixed within 7 days", RemediationSlaParams(severity=Severity.HIGH, days=7)),
    ("Findings owned within 2 days", OwnershipRequiredParams(days=2)),
    ("No live credentials", NoActiveCredentialsParams()),
    ("No secret reused across sources", NoReusedCredentialsParams(across="sources")),
)


class SourceResult(BaseModel):
    source: FindingSource
    in_scope: int
    violations: int


class ViolatingFinding(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source: FindingSource
    repository: str
    file_path: str | None
    line_number: int | None
    severity: Severity
    owner: str | None
    created_at: datetime


class PolicyResult(BaseModel):
    in_scope: int
    """Open findings the policy covers."""
    violations: int
    by_source: list[SourceResult]
    sample: list[ViolatingFinding]
    """Up to 20 violating findings, oldest first."""

    @property
    def compliant(self) -> bool:
        return self.violations == 0


def _violation(
    params: PolicyParams, session: Session, now: datetime, scope: list[ColumnElement[bool]]
) -> ColumnElement[bool]:
    if isinstance(params, RemediationSlaParams):
        index = SEVERITY_ORDER.index(params.severity)
        severities = [item.value for item in SEVERITY_ORDER[index:]]
        return and_(
            Finding.severity.in_(severities),
            Finding.created_at < now - timedelta(days=params.days),
        )
    if isinstance(params, OwnershipRequiredParams):
        return and_(
            Finding.owner.is_(None), Finding.created_at <= now - timedelta(days=params.days)
        )
    if isinstance(params, NoActiveCredentialsParams):
        return Finding.liveness == Liveness.ACTIVE.value
    spread = (
        func.count(distinct(Finding.source))
        if params.across == "sources"
        else func.count(distinct(func.coalesce(Finding.target_id, Finding.repository)))
    )
    reused = (
        select(Finding.value_fingerprint)
        .where(*scope, Finding.value_fingerprint.is_not(None))
        .group_by(Finding.value_fingerprint)
        .having(spread > 1)
    )
    return Finding.value_fingerprint.in_(reused)


def policy_sources(policy: GovernancePolicy) -> list[FindingSource]:
    return [FindingSource(item) for item in policy.sources.split(",") if item]


def evaluate(
    session: Session, policy: GovernancePolicy, now: datetime | None = None
) -> PolicyResult:
    """How the open findings in the policy's scope measure up to it."""
    now = now or datetime.now(UTC)
    params = parse_params(policy.kind, policy.params)
    scope: list[ColumnElement[bool]] = [Finding.status.in_(OPEN_STATUSES)]
    sources = policy_sources(policy)
    if sources:
        scope.append(Finding.source.in_([item.value for item in sources]))
    violation = _violation(params, session, now, scope)

    in_scope = dict(
        session.execute(
            select(Finding.source, func.count()).where(*scope).group_by(Finding.source)
        ).all()
    )
    violating = dict(
        session.execute(
            select(Finding.source, func.count()).where(*scope, violation).group_by(Finding.source)
        ).all()
    )
    sample = session.scalars(
        select(Finding)
        .where(*scope, violation)
        .order_by(Finding.created_at, Finding.id)
        .limit(MAX_SAMPLE)
    ).all()
    by_source = [
        SourceResult(
            source=FindingSource(source),
            in_scope=int(in_scope.get(source, 0)),
            violations=int(violating.get(source, 0)),
        )
        for source in sorted(set(in_scope) | {item.value for item in sources})
    ]
    return PolicyResult(
        in_scope=sum(int(value) for value in in_scope.values()),
        violations=sum(int(value) for value in violating.values()),
        by_source=by_source,
        sample=[ViolatingFinding.model_validate(item) for item in sample],
    )
