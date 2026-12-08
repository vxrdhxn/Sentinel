"""Telling webhooks about finished scans (#150)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import database
from backend.app.config import settings
from backend.app.models.webhook import Webhook
from backend.app.scans.models import ScanExecutionStatus
from backend.app.scans.store import ScanRecord
from backend.app.webhooks.delivery import MAX_ERROR_LENGTH, DeliveryResult, WebhookSender

logger = logging.getLogger(__name__)


class WebhookEvent(StrEnum):
    SCAN_COMPLETED = "scan.completed"
    SCAN_FAILED = "scan.failed"


PING_EVENT = "ping"

_EVENT_FOR_STATUS = {
    ScanExecutionStatus.COMPLETED: WebhookEvent.SCAN_COMPLETED,
    ScanExecutionStatus.FAILED: WebhookEvent.SCAN_FAILED,
}


def default_sender() -> WebhookSender:
    return WebhookSender(
        allow_private_hosts=settings.webhook_allow_private_hosts,
        timeout_seconds=settings.webhook_timeout_seconds,
    )


def scan_payload(record: ScanRecord) -> dict[str, Any]:
    """What a webhook learns about a scan. Never secret values or finding details."""
    execution = record.execution
    return {
        "sent_at": datetime.now(UTC).isoformat(),
        "scan": {
            "id": str(record.job.id),
            "target_id": record.job.target_id,
            "status": execution.status.value,
            "finding_count": execution.finding_count,
            "error": execution.error,
            "created_at": record.job.created_at.isoformat(),
            "started_at": execution.started_at.isoformat() if execution.started_at else None,
            "finished_at": (
                (execution.completed_at or execution.failed_at).isoformat()  # type: ignore[union-attr]
                if (execution.completed_at or execution.failed_at)
                else None
            ),
        },
    }


def record_delivery(webhook: Webhook, result: DeliveryResult) -> None:
    webhook.last_delivery_at = datetime.now(UTC)
    webhook.last_status_code = result.status_code
    webhook.last_error = result.error[:MAX_ERROR_LENGTH] if result.error else None


def deliver(webhook: Webhook, event: str, payload: dict[str, Any], sender: WebhookSender) -> None:
    """Send one event to one webhook and remember the outcome on it (not committed)."""
    result = sender.send(webhook.url, webhook.secret, event, payload)
    record_delivery(webhook, result)
    if not result.ok:
        logger.warning("Webhook %s delivery %s failed", webhook.id, result.delivery_id)


class WebhookNotifier:
    """Delivers ``scan.completed`` and ``scan.failed`` to subscribed, enabled webhooks."""

    def __init__(
        self,
        session_factory: Callable[[], Session] | None = None,
        sender: WebhookSender | None = None,
    ) -> None:
        # Looked up at call time, so tests that redirect the database are honoured.
        self._session_factory = session_factory or (lambda: database.SessionLocal())
        self._sender = sender or default_sender()

    def scan_finished(self, record: ScanRecord) -> None:
        """Never raises: a webhook problem must not change the scan's outcome."""
        event = _EVENT_FOR_STATUS.get(record.execution.status)
        if event is None:
            return
        try:
            with self._session_factory() as session:
                webhooks = [
                    webhook
                    for webhook in session.scalars(select(Webhook).where(Webhook.enabled))
                    if event.value in webhook.events.split(",")
                ]
                if not webhooks:
                    return
                payload = scan_payload(record)
                for webhook in webhooks:
                    deliver(webhook, event.value, payload, self._sender)
                session.commit()
        except Exception as exc:  # noqa: BLE001 - notifications are best effort
            logger.error(
                "Notifying webhooks about scan %s failed (%s)", record.job.id, type(exc).__name__
            )
