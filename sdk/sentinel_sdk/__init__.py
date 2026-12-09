"""Python client for the Sentinel secret-governance API."""

from sentinel_sdk.client import SentinelClient
from sentinel_sdk.errors import (
    ApiError,
    ConfigurationError,
    Conflict,
    Forbidden,
    NotFound,
    RateLimited,
    ScanFailed,
    ScanTimeout,
    SentinelError,
    Unauthorized,
    ValidationFailed,
)
from sentinel_sdk.models import Finding, Page, Scan, Target, User

__version__ = "0.1.0"

__all__ = [
    "ApiError",
    "ConfigurationError",
    "Conflict",
    "Finding",
    "Forbidden",
    "NotFound",
    "Page",
    "RateLimited",
    "Scan",
    "ScanFailed",
    "ScanTimeout",
    "SentinelClient",
    "SentinelError",
    "Target",
    "Unauthorized",
    "User",
    "ValidationFailed",
]
