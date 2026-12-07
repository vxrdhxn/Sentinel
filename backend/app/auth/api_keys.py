"""Personal API keys (#144): generating them and recognising them.

A key is ``snt_`` followed by 43 URL-safe characters (256 random bits). Because keys are
random and long, a plain SHA-256 hash is enough to store them: unlike passwords they
cannot be guessed from a list, so a slow hash would only slow down every request.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

API_KEY_PREFIX = "snt_"
DISPLAY_PREFIX_LENGTH = 12
"""How much of a key is kept to tell keys apart: ``snt_`` plus 8 random characters."""


@dataclass(frozen=True)
class NewApiKey:
    key: str
    prefix: str
    key_hash: str


def is_api_key(token: str) -> bool:
    return token.startswith(API_KEY_PREFIX)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key() -> NewApiKey:
    key = API_KEY_PREFIX + secrets.token_urlsafe(32)
    return NewApiKey(key=key, prefix=key[:DISPLAY_PREFIX_LENGTH], key_hash=hash_api_key(key))
