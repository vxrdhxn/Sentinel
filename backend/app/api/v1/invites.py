"""Team invitations.

The team's owner creates an invitation for one email address and role, and sends the link
themselves: Sentinel sends no email. The link's token is returned once and stored as a
hash. It works once, until it expires, also when self-registration is off.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.accounts import new_member
from backend.app.api.v1.schemas.auth import Email, Password, UserResponse
from backend.app.auth.dependencies import AUTH_RESPONSES, get_workspace_db, require_permission
from backend.app.auth.roles import Permission, Role
from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.models.workspace import Workspace, WorkspaceInvite
from backend.app.workspaces.scope import ALL_WORKSPACES

logger = logging.getLogger(__name__)

INVITE_LIFETIME = timedelta(days=7)
MAX_INVITES = 50
"""Open invitations a team may have at once."""

router = APIRouter(
    prefix="/invites",
    tags=["team"],
    dependencies=[Depends(require_permission(Permission.USER_MANAGE))],
    responses=AUTH_RESPONSES,
)
# Used by people who have no account yet.
public_router = APIRouter(prefix="/auth/invites", tags=["authentication"])

INVALID = {404: {"description": "The invitation does not exist, was used or has expired"}}


class InviteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    role: Role = Role.VIEWER


class InviteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: Role
    created_at: datetime
    expires_at: datetime


class InviteCreatedResponse(InviteResponse):
    token: str
    """Goes into the link the owner sends. Returned only here, once."""


class InviteListResponse(BaseModel):
    items: list[InviteResponse]


class InviteTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # In the body, never in a URL, so it does not end up in access logs.
    token: str = Field(min_length=1, max_length=200)


class InviteAcceptRequest(InviteTokenRequest):
    password: Password


class InviteDetailsResponse(BaseModel):
    team: str
    email: str
    role: Role


def _hash(token: str) -> str:
    # The token is 256 random bits, so a plain hash is enough (as for API keys).
    return hashlib.sha256(token.encode()).hexdigest()


@router.get("", response_model=InviteListResponse)
def list_invites(db: Session = Depends(get_workspace_db)) -> InviteListResponse:
    """Invitations that can still be accepted, newest first."""
    invites = db.scalars(
        select(WorkspaceInvite)
        .where(WorkspaceInvite.expires_at > datetime.now(UTC))
        .order_by(WorkspaceInvite.created_at.desc())
    )
    return InviteListResponse(items=[InviteResponse.model_validate(item) for item in invites])


@router.post(
    "",
    response_model=InviteCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "The email has an account, or too many open invitations"}},
)
def create_invite(
    body: InviteCreateRequest, db: Session = Depends(get_workspace_db)
) -> InviteCreatedResponse:
    """Invite someone. A new invitation for the same email replaces the earlier one."""
    if db.scalar(select(User.id).where(User.email == body.email)) is not None:
        raise HTTPException(
            status_code=409, detail="This email already has an account; use another email"
        )
    now = datetime.now(UTC)
    db.execute(
        delete(WorkspaceInvite)
        .where((WorkspaceInvite.email == body.email) | (WorkspaceInvite.expires_at <= now))
        .execution_options(synchronize_session=False)
    )
    if (db.scalar(select(func.count()).select_from(WorkspaceInvite)) or 0) >= MAX_INVITES:
        db.rollback()
        raise HTTPException(
            status_code=409, detail=f"There are already {MAX_INVITES} open invitations"
        )
    token = secrets.token_urlsafe(32)
    invite = WorkspaceInvite(
        email=body.email,
        role=body.role.value,
        token_hash=_hash(token),
        expires_at=now + INVITE_LIFETIME,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    logger.info("Invitation %s created", invite.id)
    return InviteCreatedResponse(**InviteResponse.model_validate(invite).model_dump(), token=token)


@router.delete(
    "/{invite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "Invitation not found"}},
)
def delete_invite(invite_id: UUID, db: Session = Depends(get_workspace_db)) -> Response:
    """Withdraw an invitation: its link stops working."""
    invite = db.get(WorkspaceInvite, invite_id)
    if invite is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    db.delete(invite)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _find(db: Session, token: str, *, lock: bool = False) -> WorkspaceInvite:
    # Whoever has the token has no workspace yet: the token itself says which one.
    query = (
        select(WorkspaceInvite)
        .where(
            WorkspaceInvite.token_hash == _hash(token),
            WorkspaceInvite.expires_at > datetime.now(UTC),
        )
        .execution_options(**ALL_WORKSPACES)
    )
    invite = db.scalar(query.with_for_update() if lock else query)
    if invite is None:
        raise HTTPException(
            status_code=404,
            detail="This invitation was already used, withdrawn or has expired; ask for a new one",
        )
    return invite


@public_router.post("/lookup", response_model=InviteDetailsResponse, responses=INVALID)
def look_up_invite(
    body: InviteTokenRequest, db: Session = Depends(get_db)
) -> InviteDetailsResponse:
    """What the invitation is for, to show before accepting it."""
    invite = _find(db, body.token)
    workspace = db.get_one(Workspace, invite.workspace_id)
    return InviteDetailsResponse(team=workspace.name, email=invite.email, role=Role(invite.role))


@public_router.post(
    "/accept",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**INVALID, 409: {"description": "The email already has an account"}},
)
def accept_invite(body: InviteAcceptRequest, db: Session = Depends(get_db)) -> User:
    """Create the invited account in the team. The email and role come from the invitation."""
    invite = _find(db, body.token, lock=True)  # locked: a link used twice at once works once
    taken = HTTPException(status_code=409, detail="An account with this email already exists")
    if db.scalar(select(User.id).where(User.email == invite.email)) is not None:
        raise taken
    workspace = db.get_one(Workspace, invite.workspace_id)
    user = new_member(db, invite.email, body.password, Role(invite.role), workspace)
    db.delete(invite)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise taken from None
    db.refresh(user)
    logger.info("User %s joined workspace %s", user.id, workspace.id)
    return user
