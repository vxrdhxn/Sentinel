import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from backend.app.api.router import api_router
from backend.app.config import settings
from backend.app.database import SessionLocal, check_database_connection
from backend.app.errors import request_validation_exception_handler
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.store import ScanStoreError

logger = logging.getLogger(__name__)


def recover_interrupted_scans() -> None:
    """Fail scans a previous process left unfinished. Never prevents startup."""
    try:
        count = PostgresScanStore(SessionLocal).fail_interrupted()
    except ScanStoreError:
        logger.warning("Could not recover interrupted scans at startup")
        return
    if count:
        logger.warning("Marked %d interrupted scan(s) as failed", count)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    recover_interrupted_scans()
    yield


app = FastAPI(
    title="Sentinel",
    debug=settings.environment == "development",
    lifespan=lifespan,
)

app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
app.include_router(api_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    db_ok = check_database_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
    }
