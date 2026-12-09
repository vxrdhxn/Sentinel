from __future__ import annotations

from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.v1.schemas.scan import (
    PlatformCheckResponse,
    ScanCreateRequest,
    ScanListResponse,
    ScanResponse,
    ScanStatusResponse,
)
from backend.app.api.v1.targets import get_target_store
from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.database import SessionLocal, get_db
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.integrations.service import CompositeNotifier, PlatformCheckReporter
from backend.app.models.platform_check import PlatformCheck
from backend.app.plugins.loader import plugin_registry
from backend.app.rules.models import DetectionRule
from backend.app.rules.store import RuleStore
from backend.app.scans.configuration import ScannerRegistry, scanner_registry_with_rules
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.orchestrator import ScanOrchestrator
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.service import (
    FindingRecorder,
    InvalidScanRequestError,
    ScanFilters,
    ScanNotCancellableError,
    ScanNotFoundError,
    ScanNotifier,
    ScanService,
    StartScanCommand,
)
from backend.app.scans.store import ScanStore, ScanStoreError
from backend.app.targets.store import TargetStore
from backend.app.webhooks.notifier import WebhookNotifier

router = APIRouter(
    prefix="/scans",
    tags=["scans"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)

MAX_LIMIT = 200
UNAVAILABLE_DETAIL = "Scan storage is unavailable"


def get_scan_store() -> ScanStore:
    return PostgresScanStore(SessionLocal)


def load_enabled_rules() -> list[DetectionRule]:
    """Custom rules for a scan, read in the scan's own session (it outlives the request)."""
    with SessionLocal() as db:
        return RuleStore(db).list(enabled_only=True)


def get_scanner_registry() -> ScannerRegistry:
    """Built-in scanners, with the enabled custom detection rules (#136)."""
    return scanner_registry_with_rules(load_enabled_rules)


def get_finding_recorder() -> FindingRecorder:
    return SessionFindingRecorder(SessionLocal)


def get_scan_notifier() -> ScanNotifier:
    """Webhooks (#150), Git platform commit statuses, and notifier plugins."""
    return CompositeNotifier(
        WebhookNotifier(), PlatformCheckReporter(), *plugin_registry.notifiers()
    )


def get_scan_service(
    registry: ScannerRegistry = Depends(get_scanner_registry),
    store: ScanStore = Depends(get_scan_store),
    recorder: FindingRecorder = Depends(get_finding_recorder),
    notifier: ScanNotifier = Depends(get_scan_notifier),
) -> ScanService:
    return ScanService(
        orchestrator=ScanOrchestrator(registry=registry),
        store=store,
        recorder=recorder,
        notifier=notifier,
    )


@router.post(
    "",
    response_model=ScanResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_permission(Permission.SCAN_START))],
)
def start_scan(
    payload: ScanCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    response: Response,
    service: ScanService = Depends(get_scan_service),
    targets: TargetStore = Depends(get_target_store),
) -> ScanResponse:
    target = targets.get(payload.target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found")

    command = StartScanCommand(
        target=target,
        configuration=payload.to_configuration(),
        exposure=payload.exposure,
        high_impact_resource=payload.high_impact_resource,
    )
    try:
        record = service.create_scan(command)
    except InvalidScanRequestError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except ScanStoreError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None

    background_tasks.add_task(service.execute_scan, record.job.id, command)
    response.headers["Location"] = str(request.url_for("get_scan_status", scan_id=record.job.id))
    return ScanResponse.from_record(record)


@router.get("", response_model=ScanListResponse)
def list_scans(
    target_id: str | None = Query(default=None, min_length=1, max_length=128),
    status: ScanExecutionStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    service: ScanService = Depends(get_scan_service),
) -> ScanListResponse:
    try:
        page = service.list_scans(
            ScanFilters(target_id=target_id, status=status),
            limit=limit,
            offset=offset,
        )
    except ScanStoreError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return ScanListResponse(
        items=[ScanStatusResponse.from_record(record) for record in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/{scan_id}", response_model=ScanStatusResponse)
def get_scan_status(
    scan_id: UUID,
    service: ScanService = Depends(get_scan_service),
) -> ScanStatusResponse:
    try:
        record = service.get_scan(scan_id)
    except ScanNotFoundError:
        raise HTTPException(status_code=404, detail="Scan not found") from None
    except ScanStoreError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return ScanStatusResponse.from_record(record)


@router.get(
    "/{scan_id}/platform-check",
    response_model=PlatformCheckResponse,
    responses={404: {"description": "Scan not found, or not started by a Git platform"}},
)
def get_platform_check(scan_id: UUID, db: Session = Depends(get_db)) -> PlatformCheck:
    """The push or pull request that started this scan, and the commit status reported."""
    check = db.scalar(select(PlatformCheck).where(PlatformCheck.scan_id == scan_id))
    if check is None:
        raise HTTPException(status_code=404, detail="Scan was not started by a Git platform")
    return check


@router.post(
    "/{scan_id}/cancel",
    response_model=ScanStatusResponse,
    dependencies=[Depends(require_permission(Permission.SCAN_START))],
    responses={
        404: {"description": "Scan not found"},
        409: {"description": "Scan has already finished"},
    },
)
def cancel_scan(
    scan_id: UUID,
    service: ScanService = Depends(get_scan_service),
) -> ScanStatusResponse:
    """Cancel a pending or running scan. Its findings are not recorded."""
    try:
        record = service.cancel_scan(scan_id)
    except ScanNotFoundError:
        raise HTTPException(status_code=404, detail="Scan not found") from None
    except ScanNotCancellableError as exc:
        raise HTTPException(status_code=409, detail=f"Scan cannot be cancelled: {exc}") from None
    except ScanStoreError:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from None
    return ScanStatusResponse.from_record(record)
