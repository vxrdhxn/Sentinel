"""Git platform webhooks: GitHub, GitLab and Bitbucket call these on pushes and pull requests.

They are not behind Sentinel's login: each platform signs its calls with the webhook
secret configured for it (``GITHUB_WEBHOOK_SECRET``...), and unsigned or wrongly signed
calls are refused. A platform without a secret is off and answers 404.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.api.v1.scans import get_scan_service
from backend.app.api.v1.targets import get_target_store
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.integrations.events import (
    IgnoredEvent,
    InvalidEventError,
    InvalidSignatureError,
    Platform,
    PushEvent,
    parse_bitbucket,
    parse_github,
    parse_gitlab,
    verify_hmac_sha256,
    verify_token,
)
from backend.app.integrations.service import PlatformCheckReporter, find_target, start_check
from backend.app.scans.service import InvalidScanRequestError, ScanService
from backend.app.scans.store import ScanStoreError
from backend.app.targets.store import TargetStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations", tags=["integrations"])

MAX_BODY_BYTES = 5 * 1024 * 1024


class PlatformEventResponse(BaseModel):
    status: str
    """``scanning`` (a scan was started), ``ignored`` or ``pong``."""
    reason: str | None = None
    scan_id: str | None = None


def get_check_reporter() -> PlatformCheckReporter:
    return PlatformCheckReporter()


def _secret(platform: Platform) -> str | None:
    secret = {
        Platform.GITHUB: settings.github_webhook_secret,
        Platform.GITLAB: settings.gitlab_webhook_secret,
        Platform.BITBUCKET: settings.bitbucket_webhook_secret,
    }[platform]
    return secret.get_secret_value() if secret is not None else None


async def _read(request: Request) -> bytes:
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Event is too large")
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Event is too large")
    return body


def _parse(
    platform: Platform, secret: str, request: Request, body: bytes
) -> PushEvent | IgnoredEvent:
    headers = request.headers
    if platform is Platform.GITHUB:
        verify_hmac_sha256(secret, body, headers.get("x-hub-signature-256"))
        return parse_github(headers.get("x-github-event"), body)
    if platform is Platform.GITLAB:
        verify_token(secret, headers.get("x-gitlab-token"))
        return parse_gitlab(headers.get("x-gitlab-event"), body)
    verify_hmac_sha256(secret, body, headers.get("x-hub-signature"))
    return parse_bitbucket(headers.get("x-event-key"), body)


@router.post(
    "/{platform}/events",
    response_model=PlatformEventResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"description": "The payload is not a valid event"},
        401: {"description": "Missing or wrong signature"},
        404: {"description": "This integration is not configured"},
        413: {"description": "The event is too large"},
    },
)
async def receive_event(
    platform: Platform,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    scans: ScanService = Depends(get_scan_service),
    targets: TargetStore = Depends(get_target_store),
    reporter: PlatformCheckReporter = Depends(get_check_reporter),
) -> PlatformEventResponse:
    """Scan the pushed branch or pull request and report a commit status when done."""
    secret = _secret(platform)
    if secret is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration is not configured")
    body = await _read(request)
    try:
        event = _parse(platform, secret, request, body)
    except InvalidSignatureError:
        logger.warning("Refused a %s event with a missing or wrong signature", platform.value)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature") from None
    except InvalidEventError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Invalid event: {exc}") from None

    if isinstance(event, IgnoredEvent):
        if event.reason == "ping":
            return PlatformEventResponse(status="pong")
        return PlatformEventResponse(status="ignored", reason=event.reason)

    target = find_target(event, targets.list())
    if target is None:
        return PlatformEventResponse(
            status="ignored", reason="no registered target for this repository"
        )
    try:
        started = start_check(event, target, scans, db)
    except InvalidScanRequestError as exc:
        return PlatformEventResponse(status="ignored", reason=str(exc))
    except ScanStoreError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Scans are unavailable") from None

    background_tasks.add_task(reporter.report_pending, started.check_id)
    background_tasks.add_task(scans.execute_scan, started.record.job.id, started.command)
    return PlatformEventResponse(status="scanning", scan_id=str(started.record.job.id))
