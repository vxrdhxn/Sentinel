from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from backend.app.analysis.context import FileContext
from backend.app.scanners.models import Liveness, ScannerMetadata


class SecretType(StrEnum):
    API_KEY = "api_key"
    ACCESS_TOKEN = "access_token"
    CLOUD_CREDENTIAL = "cloud_credential"
    PRIVATE_KEY = "private_key"
    DATABASE_CREDENTIAL = "database_credential"
    AUTH_TOKEN = "auth_token"
    GENERIC_CREDENTIAL = "generic_credential"
    UNKNOWN = "unknown"


class NormalizedFinding(BaseModel):
    secret_type: SecretType
    source: str = Field(min_length=1)
    location: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: ScannerMetadata
    # See ScanResult.present_in_current_tree.
    present_in_current_tree: bool | None = None
    # See ScanResult.liveness (#156).
    liveness: Liveness | None = None
    # Owners of the file from the repository's CODEOWNERS (#131); applied only to
    # findings nobody has assigned yet.
    suggested_owner: str | None = None
    # Context analysis: see backend/app/analysis/context.py.
    file_context: FileContext | None = None
    commit: str | None = None
    commit_author: str | None = None
    committed_at: datetime | None = None
    value_fingerprint: str | None = None
