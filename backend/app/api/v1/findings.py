from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.api.v1.schemas.finding import (
    FindingEventListResponse,
    FindingEventResponse,
    FindingListResponse,
    FindingResponse,
    FindingStatusUpdateRequest,
)
from backend.app.database import get_db
from backend.app.findings.lifecycle import InvalidFindingTransitionError
from backend.app.findings.service import (
    FindingFilters,
    FindingNotFoundError,
    FindingService,
    FindingServiceError,
)
from backend.app.models.finding import FindingSource, FindingStatus, Severity

router = APIRouter(prefix="/findings", tags=["findings"])

MAX_LIMIT = 200
UNAVAILABLE_DETAIL = "Findings are temporarily unavailable"


def get_finding_service(db: Session = Depends(get_db)) -> FindingService:
    return FindingService(db)


@router.get("", response_model=FindingListResponse)
def list_findings(
    severity: Severity | None = Query(default=None),
    status: FindingStatus | None = Query(default=None),
    source: FindingSource | None = Query(default=None),
    repository: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    service: FindingService = Depends(get_finding_service),
) -> FindingListResponse:
    filters = FindingFilters(
        severity=severity,
        status=status,
        source=source,
        repository=repository,
    )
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
) -> FindingResponse:
    try:
        finding = service.change_status(finding_id, body.status, comment=body.comment)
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
