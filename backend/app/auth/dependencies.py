from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.auth.api_keys import hash_api_key, is_api_key
from backend.app.auth.roles import Permission, permissions_for
from backend.app.auth.security import decode_access_token
from backend.app.database import get_db
from backend.app.models.api_key import ApiKey
from backend.app.models.user import User
from backend.app.workspaces.scope import set_workspace

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


LAST_USED_RESOLUTION = timedelta(minutes=1)
"""``last_used_at`` is written at most this often per key, not on every request."""


def _as_utc(value: datetime) -> datetime:
    # SQLite (used by some tests) returns naive datetimes; PostgreSQL returns aware ones.
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _user_from_api_key(key: str, db: Session) -> User | None:
    api_key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(key)))
    if api_key is None:
        return None
    now = datetime.now(UTC)
    if api_key.expires_at is not None and _as_utc(api_key.expires_at) <= now:
        return None
    user = db.get(User, api_key.user_id)
    if user is None or not user.is_active:
        return None
    if api_key.last_used_at is None or now - _as_utc(api_key.last_used_at) >= LAST_USED_RESOLUTION:
        api_key.last_used_at = now
        db.commit()
    return user


def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """The user behind the bearer token: a login token or a personal API key (#144)."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if is_api_key(token):
        key_user = _user_from_api_key(token, db)
        if key_user is None:
            raise unauthorized
        request.state.auth_method = "api_key"
        return key_user

    try:
        user_id, issued_at = decode_access_token(token)
    except (InvalidTokenError, ValueError, TypeError):
        raise unauthorized from None

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise unauthorized
    if user.password_changed_at is not None and issued_at < int(
        _as_utc(user.password_changed_at).timestamp()
    ):
        # Signed in before the password last changed: that session is over.
        raise unauthorized

    request.state.auth_method = "session"
    return user


def get_session_user(request: Request, user: User = Depends(get_current_user)) -> User:
    """The signed-in user, refusing API keys: for managing the keys themselves.

    A leaked key must not be able to create new keys that outlive its revocation.
    """
    if is_api_key_request(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sign in to manage API keys; an API key cannot manage keys",
        )
    return user


def is_api_key_request(request: Request) -> bool:
    """Whether ``get_current_user`` authenticated this request with a personal API key."""
    return getattr(request.state, "auth_method", "session") == "api_key"


def get_workspace_id(user: User = Depends(get_current_user)) -> UUID:
    """The workspace whose data this request may see and change."""
    return user.workspace_id


def get_workspace_db(
    workspace_id: UUID = Depends(get_workspace_id), db: Session = Depends(get_db)
) -> Session:
    """The request's session, limited to the signed-in user's workspace.

    Every route that touches workspace data uses this instead of ``get_db``; with plain
    ``get_db`` such a query raises ``WorkspaceScopeError``.
    """
    return set_workspace(db, workspace_id)


def require_permission(permission: Permission) -> Callable[..., User]:
    """Dependency factory: the authenticated user, if their role grants ``permission``.

    Responds 401 without a valid token (from ``get_current_user``) and 403 when the
    user lacks the permission.
    """

    def dependency(user: User = Depends(get_current_user)) -> User:
        if permission not in permissions_for(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return dependency


AUTH_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"description": "Missing, invalid or expired authentication token"},
    403: {"description": "The user may not do this"},
}
