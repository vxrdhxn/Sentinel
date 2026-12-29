"""Webhooks (#150): admins choose where scan results are sent."""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.auth.dependencies import AUTH_RESPONSES, get_workspace_db, require_permission
from backend.app.auth.roles import Permission
from backend.app.config import settings
from backend.app.models.webhook import Webhook
from backend.app.webhooks.delivery import UnsafeWebhookURLError, WebhookSender, check_webhook_url
from backend.app.webhooks.notifier import PING_EVENT, WebhookEvent, default_sender, deliver

logger = logging.getLogger(__name__)

MAX_WEBHOOKS = 20
SECRET_PREFIX = "whsec_"

router = APIRouter(
    prefix="/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(require_permission(Permission.WEBHOOK_MANAGE))],
    responses=AUTH_RESPONSES,
)


def get_webhook_sender() -> WebhookSender:
    return default_sender()


def _check_url(value: str) -> str:
    try:
        check_webhook_url(value, allow_private_hosts=settings.webhook_allow_private_hosts)
    except UnsafeWebhookURLError as exc:
        raise ValueError(str(exc)) from None
    return value.strip()


def _unique_events(value: list[WebhookEvent]) -> list[WebhookEvent]:
    return sorted(set(value), key=list(WebhookEvent).index)


class WebhookCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=2000)
    events: list[WebhookEvent] = Field(min_length=1)
    enabled: bool = True

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        return _check_url(value)

    @field_validator("events")
    @classmethod
    def unique_events(cls, value: list[WebhookEvent]) -> list[WebhookEvent]:
        return _unique_events(value)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name must not be blank")
        return value.strip()


class WebhookUpdateRequest(BaseModel):
    """Fields to change; omitted ones keep their value. The secret cannot be changed."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    url: str | None = Field(default=None, min_length=1, max_length=2000)
    events: list[WebhookEvent] | None = Field(default=None, min_length=1)
    enabled: bool | None = None

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return None if value is None else _check_url(value)

    @field_validator("events")
    @classmethod
    def unique_events(cls, value: list[WebhookEvent] | None) -> list[WebhookEvent] | None:
        return None if value is None else _unique_events(value)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Name must not be blank")
        return None if value is None else value.strip()


class WebhookResponse(BaseModel):
    id: UUID
    name: str
    url: str
    events: list[WebhookEvent]
    enabled: bool
    created_at: datetime
    last_delivery_at: datetime | None
    last_status_code: int | None
    """HTTP status of the last delivery, if the webhook answered."""
    last_error: str | None
    """Why the last delivery failed, if it did."""

    @classmethod
    def of(cls, webhook: Webhook) -> WebhookResponse:
        return cls(
            id=webhook.id,
            name=webhook.name,
            url=webhook.url,
            events=[WebhookEvent(event) for event in webhook.events.split(",") if event],
            enabled=webhook.enabled,
            created_at=webhook.created_at,
            last_delivery_at=webhook.last_delivery_at,
            last_status_code=webhook.last_status_code,
            last_error=webhook.last_error,
        )


class WebhookCreatedResponse(WebhookResponse):
    secret: str
    """Signs every delivery. Returned only here, once: store it with the receiver."""


class WebhookListResponse(BaseModel):
    items: list[WebhookResponse]


def _get(db: Session, webhook_id: UUID) -> Webhook:
    webhook = db.get(Webhook, webhook_id)
    if webhook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook not found")
    return webhook


@router.get("", response_model=WebhookListResponse)
def list_webhooks(db: Session = Depends(get_workspace_db)) -> WebhookListResponse:
    webhooks = db.scalars(select(Webhook).order_by(Webhook.created_at)).all()
    return WebhookListResponse(items=[WebhookResponse.of(webhook) for webhook in webhooks])


@router.post(
    "",
    response_model=WebhookCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": f"There are already {MAX_WEBHOOKS} webhooks"}},
)
def create_webhook(body: WebhookCreateRequest, db: Session = Depends(get_workspace_db)) -> Any:
    """Add a webhook. Copy the secret from the response: it is not shown again."""
    if (db.scalar(select(func.count()).select_from(Webhook)) or 0) >= MAX_WEBHOOKS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"There are already {MAX_WEBHOOKS} webhooks; remove one first",
        )
    now = datetime.now(UTC)
    webhook = Webhook(
        name=body.name,
        url=body.url,
        secret=SECRET_PREFIX + secrets.token_urlsafe(32),
        events=",".join(event.value for event in body.events),
        enabled=body.enabled,
        created_at=now,
        updated_at=now,
    )
    db.add(webhook)
    db.commit()
    db.refresh(webhook)
    logger.info("Webhook %s created", webhook.id)
    return WebhookCreatedResponse(**WebhookResponse.of(webhook).model_dump(), secret=webhook.secret)


@router.patch(
    "/{webhook_id}",
    response_model=WebhookResponse,
    responses={404: {"description": "Webhook not found"}},
)
def update_webhook(
    webhook_id: UUID, changes: WebhookUpdateRequest, db: Session = Depends(get_workspace_db)
) -> WebhookResponse:
    webhook = _get(db, webhook_id)
    update = changes.model_dump(exclude_unset=True, exclude_none=True)
    if "events" in update:
        update["events"] = ",".join(event.value for event in changes.events or [])
    for field, value in update.items():
        setattr(webhook, field, value)
    db.commit()
    db.refresh(webhook)
    return WebhookResponse.of(webhook)


@router.delete(
    "/{webhook_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "Webhook not found"}},
)
def delete_webhook(webhook_id: UUID, db: Session = Depends(get_workspace_db)) -> Response:
    db.delete(_get(db, webhook_id))
    db.commit()
    logger.info("Webhook %s deleted", webhook_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{webhook_id}/test",
    response_model=WebhookResponse,
    responses={404: {"description": "Webhook not found"}},
)
def test_webhook(
    webhook_id: UUID,
    db: Session = Depends(get_workspace_db),
    sender: WebhookSender = Depends(get_webhook_sender),
) -> WebhookResponse:
    """Send a ``ping`` event now, even if the webhook is disabled; the result is stored."""
    webhook = _get(db, webhook_id)
    deliver(
        webhook,
        PING_EVENT,
        {"sent_at": datetime.now(UTC).isoformat(), "webhook": {"id": str(webhook.id)}},
        sender,
    )
    db.commit()
    db.refresh(webhook)
    return WebhookResponse.of(webhook)
