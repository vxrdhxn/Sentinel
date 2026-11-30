from __future__ import annotations

from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)

from backend.app.api.v1.schemas.scan import ScanCreateRequest, ScanResponse, ScanStatusResponse
from backend.app.scanners.base import Scanner
from backend.app.scanners.git.scanner import GitScanner
from backend.app.scans.orchestrator import ScanOrchestrator
from backend.app.scans.service import ScanNotFoundError, ScanService, StartScanCommand
from backend.app.scans.store import InMemoryScanStore, ScanStore

router = APIRouter(prefix="/scans", tags=["scans"])

_scan_store = InMemoryScanStore()


def get_scan_store() -> ScanStore:
    return _scan_store


def get_scanner() -> Scanner:
    return GitScanner()


def get_scan_service(
    scanner: Scanner = Depends(get_scanner),
    store: ScanStore = Depends(get_scan_store),
) -> ScanService:
    return ScanService(orchestrator=ScanOrchestrator(scanner), store=store)


@router.post(
    "",
    response_model=ScanResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_scan(
    payload: ScanCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    response: Response,
    service: ScanService = Depends(get_scan_service),
) -> ScanResponse:
    command = StartScanCommand(**payload.model_dump())
    record = service.create_scan(command)
    background_tasks.add_task(service.execute_scan, record.job.id, command)
    response.headers["Location"] = str(request.url_for("get_scan_status", scan_id=record.job.id))
    return ScanResponse.from_record(record)


@router.get("/{scan_id}", response_model=ScanStatusResponse)
def get_scan_status(
    scan_id: UUID,
    service: ScanService = Depends(get_scan_service),
) -> ScanStatusResponse:
    try:
        record = service.get_scan(scan_id)
    except ScanNotFoundError:
        raise HTTPException(status_code=404, detail="Scan not found") from None
    return ScanStatusResponse.from_record(record)
