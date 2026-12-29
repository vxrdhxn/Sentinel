import logging
import math
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.accounts import new_owner
from backend.app.api.v1.schemas.auth import (
    AuthOptionsResponse,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from backend.app.auth.dependencies import AUTH_RESPONSES, get_current_user, is_api_key_request
from backend.app.auth.rate_limit import LoginRateLimiter, get_login_rate_limiter
from backend.app.auth.security import create_access_token, hash_password, verify_password
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])

TOO_MANY_ATTEMPTS = {
    "description": "Too many failed sign-in attempts; retry after the Retry-After seconds",
    "content": {"application/json": {"example": {"detail": "Too many failed sign-in attempts."}}},
}


def client_ip(request: Request) -> str:
    """The caller's address. Behind a trusted proxy, uvicorn sets it from X-Forwarded-For."""
    return request.client.host if request.client is not None else "unknown"


@router.get("/options", response_model=AuthOptionsResponse)
def auth_options() -> AuthOptionsResponse:
    """Public: whether the sign-in screen should offer self-registration."""
    return AuthOptionsResponse(self_registration=settings.self_registration_enabled)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_403_FORBIDDEN: {"description": "Self-registration is disabled"}},
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> User:
    """Create an account with its own, empty workspace, unless ``SELF_REGISTRATION_ENABLED=false``.

    ``personal``: a workspace of one. ``team``: a team whose owner is the new account and
    who can then invite others. Joining an existing team takes an invitation.
    """
    if not settings.self_registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is disabled; ask an administrator for an account",
        )
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = new_owner(db, payload.email, payload.password, payload.account_type, payload.team_name)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from None

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        status.HTTP_409_CONFLICT: {"description": "The account is of the other type"},
        status.HTTP_429_TOO_MANY_REQUESTS: TOO_MANY_ATTEMPTS,
    },
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
) -> TokenResponse:
    ip = client_ip(request)
    # Checked before the password, so refused attempts cost no password hashing either.
    throttle = limiter.check(ip, payload.email)
    if throttle is not None:
        logger.warning("Login throttled (%s limit) for client %s", throttle.scope, ip)
        minutes = math.ceil(throttle.retry_after / 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many failed sign-in attempts. Try again in "
                f"{minutes} minute{'s' if minutes != 1 else ''}."
            ),
            headers={"Retry-After": str(throttle.retry_after)},
        )

    user = db.scalar(select(User).where(User.email == payload.email))

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        limiter.record_failure(ip, payload.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    limiter.record_success(payload.email)
    if payload.account_type is not None and payload.account_type != user.workspace.kind:
        # Only said to someone who knows the password.
        kind = "team" if user.workspace.is_team else "personal"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This is a {kind} account. Choose {kind.capitalize()} to log in.",
        )
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
) -> User:
    return current_user


@router.post(
    "/me/password",
    response_model=TokenResponse,
    responses={
        **AUTH_RESPONSES,
        400: {"description": "The current password is wrong, or the new one is the same"},
        403: {"description": "The request was authenticated with an API key"},
        status.HTTP_429_TOO_MANY_REQUESTS: TOO_MANY_ATTEMPTS,
    },
)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
) -> TokenResponse:
    """Change your own password. Returns a fresh token; tokens issued earlier stop working.

    Wrong current passwords count as failed sign-ins, so this route cannot be used to
    guess a password past the login throttle. Personal API keys are not revoked.
    """
    if is_api_key_request(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sign in to change your password; an API key cannot change it",
        )
    ip = client_ip(request)
    throttle = limiter.check(ip, current_user.email)
    if throttle is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Try again later.",
            headers={"Retry-After": str(throttle.retry_after)},
        )
    if not verify_password(payload.current_password, current_user.password_hash):
        limiter.record_failure(ip, current_user.email)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The new password must differ from the current one",
        )

    limiter.record_success(current_user.email)
    current_user.password_hash = hash_password(payload.new_password)
    # Whole seconds, like the token's "iat", so the token below stays valid.
    current_user.password_changed_at = datetime.now(UTC).replace(microsecond=0)
    db.commit()
    logger.info("User %s changed their password", current_user.id)

    token, expires_in = create_access_token(current_user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)
