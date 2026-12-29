"""The people in a team. Every route requires ``users:manage``, which only its owner has."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.api.v1.schemas.auth import RoleUpdateRequest, UserListResponse, UserResponse
from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.database import get_db
from backend.app.models.api_key import ApiKey
from backend.app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(require_permission(Permission.USER_MANAGE))],
    responses=AUTH_RESPONSES,
)


def _teammate(db: Session, user_id: UUID, owner: User) -> User:
    """Someone else in the owner's team; people outside it do not exist here."""
    user = db.scalar(
        select(User).where(User.id == user_id, User.workspace_id == owner.workspace_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("", response_model=UserListResponse)
def list_users(
    db: Session = Depends(get_db), owner: User = Depends(require_permission(Permission.USER_MANAGE))
) -> UserListResponse:
    """Everyone in your team."""
    users = db.scalars(
        select(User).where(User.workspace_id == owner.workspace_id).order_by(User.email)
    ).all()
    return UserListResponse(items=[UserResponse.model_validate(user) for user in users])


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    responses={
        404: {"description": "User not found"},
        409: {"description": "The owner cannot change their own role"},
    },
)
def update_user_role(
    user_id: UUID,
    body: RoleUpdateRequest,
    db: Session = Depends(get_db),
    owner: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> User:
    if user_id == owner.id:
        # The owner stays an admin: nobody else can manage the team.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot change your own role",
        )

    user = _teammate(db, user_id, owner)
    previous = user.role
    user.role = body.role.value
    db.commit()
    db.refresh(user)
    logger.info("User %s role changed %s -> %s by %s", user.id, previous, user.role, owner.id)
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"description": "User not found"},
        409: {"description": "The owner cannot remove themselves"},
    },
)
def remove_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    owner: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> Response:
    """Remove someone from the team and delete their account and API keys.

    Their access ends at once. The team's data stays, including their name in its history.
    """
    if user_id == owner.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="You cannot remove yourself"
        )
    user = _teammate(db, user_id, owner)
    db.execute(delete(ApiKey).where(ApiKey.user_id == user.id))
    db.delete(user)
    db.commit()
    logger.info("User %s removed by %s", user_id, owner.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
