"""Kubernetes cluster connections: which kubeconfig contexts exist, and whether one works.

Only for admins of the workspace that may use the server's own access (``server:use``).
Context names are returned; nothing else from the
kubeconfig (servers, users, credentials) ever is.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.api.v1.targets import get_target_store
from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.config import settings
from backend.app.kubernetes.location import ClusterLocation, parse_cluster_url
from backend.app.kubernetes.reader import ClusterConnectionError, ClusterReader, KubeClusterReader
from backend.app.targets.store import TargetStore

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/kubernetes",
    tags=["kubernetes"],
    dependencies=[
        Depends(require_permission(Permission.TARGET_MANAGE)),
        Depends(require_permission(Permission.SERVER_USE)),
    ],
    responses=AUTH_RESPONSES,
)

MAX_LISTED_NAMESPACES = 50


class ContextListResponse(BaseModel):
    enabled: bool
    contexts: list[str]
    current: str | None
    error: str | None = None


class ConnectionCheckResponse(BaseModel):
    ok: bool
    server_version: str | None = None
    namespaces: list[str] = []
    """Namespaces the scan would cover (the first 50)."""
    namespace_count: int = 0
    error: str | None = None


def get_reader_factory() -> Callable[[ClusterLocation], ClusterReader]:
    return KubeClusterReader


def _require_enabled() -> None:
    if not settings.kubernetes_enabled:
        raise HTTPException(
            status_code=409, detail="Kubernetes targets are turned off; set KUBERNETES_ENABLED=true"
        )


@router.get("/contexts", response_model=ContextListResponse)
def list_contexts() -> ContextListResponse:
    """Context names in the server's kubeconfig, to build ``kubernetes://<context>`` URLs."""
    if not settings.kubernetes_enabled:
        return ContextListResponse(enabled=False, contexts=[], current=None)
    from kubernetes import config
    from kubernetes.config.config_exception import ConfigException

    try:
        contexts, current = config.list_kube_config_contexts(
            config_file=settings.kubeconfig or None
        )
    except (ConfigException, OSError, ValueError, TypeError) as exc:
        logger.warning("Reading the kubeconfig failed (%s)", type(exc).__name__)
        return ContextListResponse(
            enabled=True, contexts=[], current=None, error="no readable kubeconfig"
        )
    names = sorted(str(item.get("name")) for item in contexts or [] if item.get("name"))
    return ContextListResponse(
        enabled=True,
        contexts=names,
        current=str(current.get("name")) if current and current.get("name") else None,
    )


@router.post(
    "/targets/{target_id}/check",
    response_model=ConnectionCheckResponse,
    responses={404: {"description": "Not a Kubernetes target"}, 409: {"description": "Off"}},
)
def check_connection(
    target_id: str,
    targets: TargetStore = Depends(get_target_store),
    reader_factory: Callable[[ClusterLocation], ClusterReader] = Depends(get_reader_factory),
) -> ConnectionCheckResponse:
    """Connect to the target's cluster and list what a scan would cover. Changes nothing."""
    _require_enabled()
    target = targets.get(target_id)
    if target is None or not target.is_kubernetes:
        raise HTTPException(status_code=404, detail="Kubernetes target not found")
    location = parse_cluster_url(target.url)
    try:
        reader = reader_factory(location)
        version = reader.version()
        namespaces = list(location.namespaces) or reader.namespaces()
    except ClusterConnectionError as exc:
        return ConnectionCheckResponse(ok=False, error=str(exc))
    return ConnectionCheckResponse(
        ok=True,
        server_version=version,
        namespaces=namespaces[:MAX_LISTED_NAMESPACES],
        namespace_count=len(namespaces),
    )
