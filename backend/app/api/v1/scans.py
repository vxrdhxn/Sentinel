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
from backend.app.auth.dependencies import (
    AUTH_RESPONSES,
    get_current_user,
    get_workspace_db,
    get_workspace_id,
    require_permission,
)
from backend.app.auth.roles import Permission
from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.integrations.service import CompositeNotifier, PlatformCheckReporter
from backend.app.models.platform_check import PlatformCheck
from backend.app.models.user import User
from backend.app.models.workspace import Workspace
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
    TooManyScansError,
)
from backend.app.scans.store import ScanStore, ScanStoreError
from backend.app.targets.store import TargetStore
from backend.app.webhooks.notifier import WebhookNotifier
from backend.app.workspaces.scope import workspace_sessions

router = APIRouter(
    prefix="/scans",
    tags=["scans"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)

MAX_LIMIT = 200
UNAVAILABLE_DETAIL = "Scan storage is unavailable"


# Scans run after the request has finished, so everything here opens its own sessions, each
# limited to the workspace the scan belongs to.


def get_workspace(user: User = Depends(get_current_user)) -> Workspace:
    return user.workspace


def get_scan_store(workspace_id: UUID = Depends(get_workspace_id)) -> ScanStore:
    return PostgresScanStore(workspace_sessions(SessionLocal, workspace_id))


def load_enabled_rules(workspace_id: UUID) -> list[DetectionRule]:
    """Custom rules for a scan, read in the scan's own session (it outlives the request)."""
    with workspace_sessions(SessionLocal, workspace_id)() as db:
        return RuleStore(db).list(enabled_only=True)


def get_scanner_registry(workspace: Workspace = Depends(get_workspace)) -> ScannerRegistry:
    """Built-in scanners, with the workspace's enabled custom detection rules (#136)."""
    workspace_id = workspace.id
    return scanner_registry_with_rules(
        lambda: load_enabled_rules(workspace_id), plugins=workspace.server_access
    )


def get_finding_recorder(workspace_id: UUID = Depends(get_workspace_id)) -> FindingRecorder:
    return SessionFindingRecorder(workspace_sessions(SessionLocal, workspace_id))


def get_scan_notifier(workspace: Workspace = Depends(get_workspace)) -> ScanNotifier:
    """The workspace's webhooks (#150). Git platform statuses and notifier plugins belong to
    whoever runs the server, so only their workspace's scans reach those."""
    sessions = workspace_sessions(SessionLocal, workspace.id)
    webhooks = WebhookNotifier(sessions)
    if not workspace.server_access:
        return webhooks
    return CompositeNotifier(
        webhooks, PlatformCheckReporter(sessions), *plugin_registry.notifiers()
    )


def get_scan_service(
    workspace: Workspace = Depends(get_workspace),
    registry: ScannerRegistry = Depends(get_scanner_registry),
    store: ScanStore = Depends(get_scan_store),
    recorder: FindingRecorder = Depends(get_finding_recorder),
    notifier: ScanNotifier = Depends(get_scan_notifier),
) -> ScanService:
    return ScanService(
        orchestrator=ScanOrchestrator(registry=registry, server_access=workspace.server_access),
        store=store,
        recorder=recorder,
        notifier=notifier,
        max_unfinished=(
            None if workspace.server_access else settings.max_concurrent_scans_per_workspace
        ),
    )


def server_scan_service(workspace: Workspace) -> ScanService:
    """The scan service of the workspace with server access, for Git platform events, which
    have no signed-in user."""
    return get_scan_service(
        workspace,
        get_scanner_registry(workspace),
        get_scan_store(workspace.id),
        get_finding_recorder(workspace.id),
        get_scan_notifier(workspace),
    )


@router.post(
    "",
    response_model=ScanResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_permission(Permission.SCAN_START))],
    responses={429: {"description": "Your earlier scans have not finished yet"}},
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
    except TooManyScansError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from None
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
def get_platform_check(scan_id: UUID, db: Session = Depends(get_workspace_db)) -> PlatformCheck:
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
