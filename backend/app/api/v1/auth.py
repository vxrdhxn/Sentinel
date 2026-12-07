import logging
import math

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.v1.schemas.auth import (
    AuthOptionsResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from backend.app.auth.dependencies import get_current_user
from backend.app.auth.rate_limit import LoginRateLimiter, get_login_rate_limiter
from backend.app.auth.roles import DEFAULT_ROLE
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
    """Create a read-only viewer account, unless ``SELF_REGISTRATION_ENABLED=false``."""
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

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=DEFAULT_ROLE.value,
        is_active=True,
    )
    db.add(user)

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
    responses={status.HTTP_429_TOO_MANY_REQUESTS: TOO_MANY_ATTEMPTS},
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
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
) -> User:
    return current_user
