from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.analysis.ai import (
    PROVIDER_NAMES,
    AIUnavailableError,
    Ask,
    analyze,
    ask_model,
    model_in_use,
)
from backend.app.api.v1.schemas.finding import (
    FindingEventListResponse,
    FindingEventResponse,
    FindingListResponse,
    FindingNoteCreateRequest,
    FindingOwnerUpdateRequest,
    FindingResponse,
    FindingStatusUpdateRequest,
    FindingSummaryResponse,
    FindingTrendDay,
    FindingTrendsResponse,
    RelatedFindingsResponse,
    RemediationResponse,
)
from backend.app.auth.dependencies import AUTH_RESPONSES, get_workspace_db, require_permission
from backend.app.auth.roles import Permission
from backend.app.config import settings
from backend.app.findings.export import MAX_ROWS as MAX_EXPORT_ROWS
from backend.app.findings.export import export_findings_csv
from backend.app.findings.lifecycle import InvalidFindingTransitionError
from backend.app.findings.remediation import remediation_for
from backend.app.findings.service import (
    FindingFilters,
    FindingNotFoundError,
    FindingService,
    FindingServiceError,
)
from backend.app.findings.trends import DEFAULT_DAYS, MAX_DAYS, MIN_DAYS
from backend.app.models.ai_analysis import FindingAIAnalysis
from backend.app.models.finding import (
    OWNER_MAX_LENGTH,
    Finding,
    FindingSource,
    FindingStatus,
    Severity,
)
from backend.app.models.secret import SecretType
from backend.app.models.user import User
from backend.app.scanners.models import Liveness

router = APIRouter(
    prefix="/findings",
    tags=["findings"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)

MAX_LIMIT = 200
SEARCH_MAX_LENGTH = 200
UNAVAILABLE_DETAIL = "Findings are temporarily unavailable"


def get_finding_service(db: Session = Depends(get_workspace_db)) -> FindingService:
    return FindingService(db)


def finding_filters(
    severity: Severity | None = Query(default=None),
    status: FindingStatus | None = Query(default=None),
    source: FindingSource | None = Query(default=None),
    repository: str | None = Query(default=None),
    owner: str | None = Query(default=None, max_length=OWNER_MAX_LENGTH),
    liveness: Liveness | None = Query(
        default=None, description="Only findings whose last liveness check had this result"
    ),
    q: str | None = Query(
        default=None,
        max_length=SEARCH_MAX_LENGTH,
        description=(
            "Case-insensitive text to find in the repository, file path, owner or secret type"
        ),
    ),
) -> FindingFilters:
    """The findings list filters, shared by the list and the CSV export (#148)."""
    search = q.strip() if q is not None else ""
    return FindingFilters(
        severity=severity,
        status=status,
        source=source,
        repository=repository,
        owner=owner,
        liveness=liveness,
        query=search or None,
    )


@router.get("", response_model=FindingListResponse)
def list_findings(
    filters: FindingFilters = Depends(finding_filters),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    service: FindingService = Depends(get_finding_service),
) -> FindingListResponse:
    try:
        page = service.list_findings(filters, limit=limit, offset=offset)
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingListResponse(
        items=[FindingResponse.model_validate(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/export",
    response_class=Response,
    responses={
        200: {
            "content": {"text/csv": {}},
            "description": "Matching findings as CSV, newest first. "
            "`X-Total-Count` is the number of rows; `X-Truncated: true` if the export "
            f"stopped at {MAX_EXPORT_ROWS} rows.",
        }
    },
)
def export_findings(
    filters: FindingFilters = Depends(finding_filters),
    service: FindingService = Depends(get_finding_service),
) -> Response:
    """Every finding matching the list filters, as a CSV download (#148). No secret values."""
    try:
        export = export_findings_csv(service, filters, max_rows=MAX_EXPORT_ROWS)
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    filename = f"sentinel-findings-{datetime.now(UTC):%Y%m%d}.csv"
    return Response(
        content=export.csv,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Total-Count": str(export.rows),
            "X-Truncated": "true" if export.rows < export.matched else "false",
            "Cache-Control": "no-store",
        },
    )


@router.get("/summary", response_model=FindingSummaryResponse)
def get_findings_summary(
    target_id: str | None = Query(default=None),
    service: FindingService = Depends(get_finding_service),
) -> FindingSummaryResponse:
    try:
        summary = service.get_summary(target_id)
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None

    return FindingSummaryResponse(
        total=summary.total,
        by_severity=summary.by_severity,
        by_status=summary.by_status,
        by_target=[{"target_id": target, "count": count} for target, count in summary.by_target],
    )


@router.get("/trends", response_model=FindingTrendsResponse)
def get_findings_trends(
    days: int = Query(default=DEFAULT_DAYS, ge=MIN_DAYS, le=MAX_DAYS),
    target_id: str | None = Query(default=None),
    service: FindingService = Depends(get_finding_service),
) -> FindingTrendsResponse:
    """Daily counts for the last ``days`` days (UTC), oldest first, ending today (#146)."""
    try:
        trend = service.get_trends(days, target_id)
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingTrendsResponse(
        days=[
            FindingTrendDay(
                date=day.date,
                opened=day.opened,
                resolved=day.resolved,
                reopened=day.reopened,
                open=day.open,
            )
            for day in trend
        ]
    )


@router.get("/{finding_id}", response_model=FindingResponse)
def get_finding(
    finding_id: UUID,
    service: FindingService = Depends(get_finding_service),
) -> FindingResponse:
    try:
        finding = service.get_finding(finding_id)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingResponse.model_validate(finding)


@router.get(
    "/{finding_id}/related",
    response_model=RelatedFindingsResponse,
    responses={404: {"description": "Finding not found"}},
)
def list_related_findings(
    finding_id: UUID,
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    service: FindingService = Depends(get_finding_service),
) -> RelatedFindingsResponse:
    """Where else the same secret value was found: other files, branches or repositories.

    Occurrences are linked by a keyed fingerprint of the value, which is never returned.
    """
    try:
        related, total = service.list_related(finding_id, limit)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return RelatedFindingsResponse(
        items=[FindingResponse.model_validate(item) for item in related], total=total
    )


@router.get(
    "/{finding_id}/remediation",
    response_model=RemediationResponse,
    responses={404: {"description": "Finding not found"}},
)
def get_finding_remediation(
    finding_id: UUID,
    service: FindingService = Depends(get_finding_service),
) -> RemediationResponse:
    """How to fix the finding: ordered steps for its secret type and current state."""
    try:
        finding = service.get_finding(finding_id)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    secret_type = finding.secret.secret_type if finding.secret is not None else SecretType.UNKNOWN
    guide = remediation_for(
        SecretType(secret_type),
        status=FindingStatus(finding.status),
        verification_status=finding.verification_status,
    )
    return RemediationResponse(finding_id=finding.id, **guide.model_dump())


@router.patch(
    "/{finding_id}/status",
    response_model=FindingResponse,
    responses={
        404: {"description": "Finding not found"},
        409: {"description": "The status change is not an allowed transition"},
    },
)
def update_finding_status(
    finding_id: UUID,
    body: FindingStatusUpdateRequest,
    service: FindingService = Depends(get_finding_service),
    user: User = Depends(require_permission(Permission.FINDING_TRIAGE)),
) -> FindingResponse:
    try:
        finding = service.change_status(
            finding_id, body.status, comment=body.comment, actor=user.email
        )
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except InvalidFindingTransitionError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid status transition: {exc.current.value} -> {exc.requested.value}",
        ) from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingResponse.model_validate(finding)


@router.patch(
    "/{finding_id}/owner",
    response_model=FindingResponse,
    responses={404: {"description": "Finding not found"}},
)
def update_finding_owner(
    finding_id: UUID,
    body: FindingOwnerUpdateRequest,
    service: FindingService = Depends(get_finding_service),
    user: User = Depends(require_permission(Permission.FINDING_TRIAGE)),
) -> FindingResponse:
    try:
        finding = service.change_owner(finding_id, body.owner, actor=user.email)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingResponse.model_validate(finding)


@router.post(
    "/{finding_id}/notes",
    response_model=FindingEventResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"description": "Finding not found"}},
)
def add_finding_note(
    finding_id: UUID,
    body: FindingNoteCreateRequest,
    service: FindingService = Depends(get_finding_service),
    user: User = Depends(require_permission(Permission.FINDING_TRIAGE)),
) -> FindingEventResponse:
    try:
        event = service.add_note(finding_id, body.note, actor=user.email)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingEventResponse.model_validate(event)


@router.get(
    "/{finding_id}/events",
    response_model=FindingEventListResponse,
    responses={404: {"description": "Finding not found"}},
)
def list_finding_events(
    finding_id: UUID,
    service: FindingService = Depends(get_finding_service),
) -> FindingEventListResponse:
    try:
        events = service.list_events(finding_id)
    except FindingNotFoundError:
        raise HTTPException(status_code=404, detail="Finding not found") from None
    except FindingServiceError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return FindingEventListResponse(
        items=[FindingEventResponse.model_validate(event) for event in events]
    )


def get_ask() -> Ask:
    """How the model is asked; tests replace it so they never call a real API."""
    return ask_model


class AIAnalysisResponse(BaseModel):
    """The model's assessment of a finding. Advice only: it changes nothing on the finding."""

    model_config = ConfigDict(from_attributes=True)

    finding_id: UUID
    model: str
    verdict: Literal["likely_real", "likely_false_positive", "uncertain"]
    priority: Literal["low", "medium", "high", "critical"]
    summary: str
    reasoning: str
    remediation_steps: list[str]
    requested_by: str
    input_tokens: int
    output_tokens: int
    created_at: datetime


class AIStatusResponse(BaseModel):
    enabled: bool
    provider: str = Field(description="Who receives the finding's metadata, such as Claude")
    model: str


@router.get("/ai-analysis/status", response_model=AIStatusResponse)
def get_ai_status() -> AIStatusResponse:
    """Whether AI-assisted analysis is on, so clients can offer it."""
    return AIStatusResponse(
        enabled=settings.ai_analysis_enabled,
        provider=PROVIDER_NAMES[settings.ai_provider],
        model=model_in_use(),
    )


@router.get(
    "/{finding_id}/ai-analysis",
    response_model=AIAnalysisResponse,
    responses={404: {"description": "Finding not found, or never analysed"}},
)
def get_ai_analysis(finding_id: UUID, db: Session = Depends(get_workspace_db)) -> FindingAIAnalysis:
    """The latest AI analysis of the finding."""
    record = db.scalar(
        select(FindingAIAnalysis)
        .where(FindingAIAnalysis.finding_id == finding_id)
        .order_by(FindingAIAnalysis.created_at.desc())
        .limit(1)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No AI analysis for this finding")
    return record


@router.post(
    "/{finding_id}/ai-analysis",
    response_model=AIAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Finding not found"},
        409: {"description": "AI analysis is turned off"},
        429: {"description": "Daily limit reached, or the AI provider is rate limiting"},
        502: {"description": "The model declined or answered badly"},
        503: {"description": "The AI provider is unreachable or rejected the key"},
    },
)
def request_ai_analysis(
    finding_id: UUID,
    db: Session = Depends(get_workspace_db),
    user: User = Depends(require_permission(Permission.FINDING_TRIAGE)),
    ask: Ask = Depends(get_ask),
) -> FindingAIAnalysis:
    """Ask the AI provider to assess the finding (one API request). Sends no secret values."""
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    try:
        limit = None if user.workspace.server_access else settings.ai_analysis_workspace_daily_limit
        return analyze(db, finding, user.email, ask=ask, workspace_limit=limit)
    except AIUnavailableError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None
