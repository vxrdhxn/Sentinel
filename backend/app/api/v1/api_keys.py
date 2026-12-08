"""Personal API keys (#144). Every signed-in user manages their own keys.

These routes refuse API keys (``get_session_user``): a key can call the rest of the API
as its owner, but never create, list or revoke keys.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.auth.api_keys import generate_api_key
from backend.app.auth.dependencies import AUTH_RESPONSES, get_session_user
from backend.app.database import get_db
from backend.app.models.api_key import ApiKey
from backend.app.models.user import User

logger = logging.getLogger(__name__)

MAX_KEYS_PER_USER = 25
MAX_EXPIRY_DAYS = 365

router = APIRouter(
    prefix="/api-keys",
    tags=["api-keys"],
    responses={
        **AUTH_RESPONSES,
        403: {"description": "The request was authenticated with an API key"},
    },
)


class ApiKeyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    expires_in_days: int | None = Field(default=None, ge=1, le=MAX_EXPIRY_DAYS)
    """Days until the key stops working; omit for a key that does not expire."""

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value


class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    prefix: str
    """The key's first characters, to tell keys apart. Never enough to use it."""
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None


class ApiKeyCreatedResponse(ApiKeyResponse):
    key: str
    """The full key. Returned only here, once: it cannot be retrieved later."""


class ApiKeyListResponse(BaseModel):
    items: list[ApiKeyResponse]


@router.get("", response_model=ApiKeyListResponse)
def list_api_keys(
    db: Session = Depends(get_db), user: User = Depends(get_session_user)
) -> ApiKeyListResponse:
    """Your keys, newest first. Expired keys are listed until you revoke them."""
    keys = db.scalars(
        select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
    ).all()
    return ApiKeyListResponse(items=[ApiKeyResponse.model_validate(key) for key in keys])


@router.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": f"You already have {MAX_KEYS_PER_USER} keys"}},
)
def create_api_key(
    body: ApiKeyCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_session_user),
) -> ApiKeyCreatedResponse:
    """Create a key. Copy it from the response: it is not shown again."""
    count = db.scalar(select(func.count()).select_from(ApiKey).where(ApiKey.user_id == user.id))
    if (count or 0) >= MAX_KEYS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already have {MAX_KEYS_PER_USER} API keys; revoke one first",
        )

    new_key = generate_api_key()
    now = datetime.now(UTC)
    record = ApiKey(
        user_id=user.id,
        name=body.name,
        prefix=new_key.prefix,
        key_hash=new_key.key_hash,
        expires_at=now + timedelta(days=body.expires_in_days) if body.expires_in_days else None,
        created_at=now,
        updated_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("API key %s (%s) created by user %s", record.id, record.prefix, user.id)
    return ApiKeyCreatedResponse(
        **ApiKeyResponse.model_validate(record).model_dump(), key=new_key.key
    )


@router.delete(
    "/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "You have no key with this id"}},
)
def revoke_api_key(
    key_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_session_user),
) -> Response:
    """Revoke a key. It stops working immediately."""
    record = db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id))
    if record is None:
        # Other users' keys are reported as missing, so ids cannot be probed.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    db.delete(record)
    db.commit()
    logger.info("API key %s (%s) revoked by user %s", key_id, record.prefix, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
