from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from backend.app.config import settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(user_id: UUID) -> tuple[str, int]:
    expires_in = settings.access_token_expire_seconds
    issued_at = datetime.now(UTC)
    expires_at = issued_at + timedelta(seconds=expires_in)
    token = jwt.encode(
        # "iat" lets a password change revoke tokens issued before it (see dependencies).
        {"sub": str(user_id), "iat": issued_at, "exp": expires_at},
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    return token, expires_in


def decode_access_token(token: str) -> tuple[UUID, int]:
    """The token's user id and its issued-at time in epoch seconds (0 if it has none)."""
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "exp"]},
    )
    issued_at = payload.get("iat", 0)
    if not isinstance(issued_at, int | float):
        raise ValueError("invalid iat claim")
    return UUID(payload["sub"]), int(issued_at)
