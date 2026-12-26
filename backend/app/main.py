import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.router import api_router
from backend.app.config import settings
from backend.app.database import SessionLocal, check_database_connection, engine
from backend.app.errors import request_validation_exception_handler
from backend.app.logging import configure_logging
from backend.app.metrics import MetricsMiddleware
from backend.app.metrics import router as metrics_router
from backend.app.request_context import REQUEST_ID_HEADER, RequestContextMiddleware
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.store import ScanStoreError
from backend.app.security_headers import SecurityHeadersMiddleware
from backend.app.tracing import configure_tracing
from backend.app.website import serve_website

configure_logging(settings.log_level, settings.log_format)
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
app.include_router(metrics_router)
serve_website(app, settings.web_dir)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(MetricsMiddleware)
if settings.cors_origins:
    # Only the configured origins; bearer tokens, not cookies, so no credentials mode.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
        max_age=600,
    )
# Added last, so it is outermost: the request id covers every other middleware's logs.
app.add_middleware(RequestContextMiddleware)
# Wraps the whole middleware stack, so a request's logs carry its trace id (#158).
configure_tracing(app, engine, settings)


@app.get("/health")
def health_check() -> dict[str, str]:
    db_ok = check_database_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
    }
