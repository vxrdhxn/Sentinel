"""Governance: policies every source's findings must meet, and how they measure up.

Anyone who may read findings sees the report; admins (``governance:manage``) manage the
policies.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth.dependencies import AUTH_RESPONSES, get_workspace_db, require_permission
from backend.app.auth.roles import Permission
from backend.app.governance.policies import (
    RECOMMENDED,
    PolicyKind,
    SourceResult,
    ViolatingFinding,
    describe,
    evaluate,
    parse_params,
    policy_sources,
)
from backend.app.models.finding import FindingSource
from backend.app.models.governance_policy import GovernancePolicy

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/governance",
    tags=["governance"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)
MANAGE = [Depends(require_permission(Permission.GOVERNANCE_MANAGE))]
MAX_POLICIES = 50


class PolicyResponse(BaseModel):
    id: UUID
    name: str
    kind: PolicyKind
    params: dict[str, Any]
    sources: list[FindingSource] = Field(description="Sources covered; empty means all")
    enabled: bool
    description: str


class PolicyListResponse(BaseModel):
    items: list[PolicyResponse]


class _PolicyFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", check_fields=False)
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


class PolicyCreateRequest(_PolicyFields):
    name: str = Field(min_length=1, max_length=100)
    kind: PolicyKind
    params: dict[str, Any] = Field(default_factory=dict)
    sources: list[FindingSource] = Field(default_factory=list, max_length=4)
    enabled: bool = True


class PolicyUpdateRequest(_PolicyFields):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    params: dict[str, Any] | None = None
    sources: list[FindingSource] | None = Field(default=None, max_length=4)
    enabled: bool | None = None


class PolicyReport(BaseModel):
    policy: PolicyResponse
    compliant: bool
    in_scope: int
    violations: int
    by_source: list[SourceResult]
    sample: list[ViolatingFinding]


class GovernanceReport(BaseModel):
    generated_at: datetime
    policy_count: int
    compliant_count: int
    policies: list[PolicyReport]


def _response(policy: GovernancePolicy) -> PolicyResponse:
    params = parse_params(policy.kind, policy.params)
    return PolicyResponse(
        id=policy.id,
        name=policy.name,
        kind=PolicyKind(policy.kind),
        params=params.model_dump(mode="json", exclude={"kind"}),
        sources=policy_sources(policy),
        enabled=policy.enabled,
        description=describe(params),
    )


def _params(kind: str, params: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed = parse_params(kind, params)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[
                {
                    "type": "value_error",
                    "loc": ["body", "params", *[str(part) for part in error["loc"][1:]]],
                    "msg": error["msg"],
                }
                for error in exc.errors(include_url=False, include_input=False)
            ],
        ) from None
    return parsed.model_dump(mode="json", exclude={"kind"})


def _sources(values: list[FindingSource]) -> str:
    return ",".join(sorted({item.value for item in values}))


def _get(db: Session, policy_id: UUID) -> GovernancePolicy:
    policy = db.get(GovernancePolicy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A policy with this name exists") from None


@router.get("/report", response_model=GovernanceReport)
def get_report(db: Session = Depends(get_workspace_db)) -> GovernanceReport:
    """Every enabled policy, evaluated against the open findings now."""
    now = datetime.now(UTC)
    reports = []
    for policy in db.scalars(
        select(GovernancePolicy).where(GovernancePolicy.enabled).order_by(GovernancePolicy.name)
    ):
        result = evaluate(db, policy, now)
        reports.append(
            PolicyReport(
                policy=_response(policy),
                compliant=result.compliant,
                in_scope=result.in_scope,
                violations=result.violations,
                by_source=result.by_source,
                sample=result.sample,
            )
        )
    return GovernanceReport(
        generated_at=now,
        policy_count=len(reports),
        compliant_count=sum(item.compliant for item in reports),
        policies=reports,
    )


@router.get("/policies", response_model=PolicyListResponse)
def list_policies(db: Session = Depends(get_workspace_db)) -> PolicyListResponse:
    policies = db.scalars(select(GovernancePolicy).order_by(GovernancePolicy.name))
    return PolicyListResponse(items=[_response(item) for item in policies])


@router.post(
    "/policies",
    response_model=PolicyResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=MANAGE,
    responses={409: {"description": "Name taken, or too many policies"}},
)
def create_policy(
    body: PolicyCreateRequest, db: Session = Depends(get_workspace_db)
) -> PolicyResponse:
    if len(db.scalars(select(GovernancePolicy.id)).all()) >= MAX_POLICIES:
        raise HTTPException(status_code=409, detail=f"At most {MAX_POLICIES} policies")
    policy = GovernancePolicy(
        name=body.name,
        kind=body.kind.value,
        params=_params(body.kind.value, body.params),
        sources=_sources(body.sources),
        enabled=body.enabled,
    )
    db.add(policy)
    _commit(db)
    db.refresh(policy)
    return _response(policy)


@router.post(
    "/policies/recommended",
    response_model=PolicyListResponse,
    dependencies=MANAGE,
)
def add_recommended_policies(db: Session = Depends(get_workspace_db)) -> PolicyListResponse:
    """Add the recommended policies that are not there yet (matched by name)."""
    existing = set(db.scalars(select(GovernancePolicy.name)))
    added = []
    for name, params in RECOMMENDED:
        if name in existing:
            continue
        policy = GovernancePolicy(
            name=name,
            kind=params.kind.value,
            params=params.model_dump(mode="json", exclude={"kind"}),
            sources="",
            enabled=True,
        )
        db.add(policy)
        added.append(policy)
    _commit(db)
    return PolicyListResponse(items=[_response(item) for item in added])


@router.patch(
    "/policies/{policy_id}",
    response_model=PolicyResponse,
    dependencies=MANAGE,
    responses={404: {"description": "Policy not found"}},
)
def update_policy(
    policy_id: UUID, body: PolicyUpdateRequest, db: Session = Depends(get_workspace_db)
) -> PolicyResponse:
    policy = _get(db, policy_id)
    if body.name is not None:
        policy.name = body.name
    if body.params is not None:
        policy.params = _params(policy.kind, body.params)
    if body.sources is not None:
        policy.sources = _sources(body.sources)
    if body.enabled is not None:
        policy.enabled = body.enabled
    _commit(db)
    db.refresh(policy)
    return _response(policy)


@router.delete(
    "/policies/{policy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=MANAGE,
    responses={404: {"description": "Policy not found"}},
)
def delete_policy(policy_id: UUID, db: Session = Depends(get_workspace_db)) -> Response:
    db.delete(_get(db, policy_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
