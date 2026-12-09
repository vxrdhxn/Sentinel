"""Installed plugins and whether they loaded (admins, ``settings:read``)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.plugins.loader import PluginKind, PluginState, allowed_names, plugin_registry

router = APIRouter(
    prefix="/plugins",
    tags=["plugins"],
    dependencies=[Depends(require_permission(Permission.SETTINGS_READ))],
    responses=AUTH_RESPONSES,
)


class PluginResponse(BaseModel):
    name: str
    kind: PluginKind
    state: PluginState
    package: str | None
    version: str | None
    error: str | None


class PluginListResponse(BaseModel):
    items: list[PluginResponse]
    allowed: list[str]
    """Names listed in PLUGINS."""
    missing: list[str]
    """Names listed in PLUGINS that no installed package provides."""


@router.get("", response_model=PluginListResponse)
def list_plugins() -> PluginListResponse:
    plugins = plugin_registry.plugins()
    allowed = sorted(allowed_names())
    installed = {plugin.name for plugin in plugins}
    return PluginListResponse(
        items=[
            PluginResponse(
                name=plugin.name,
                kind=plugin.kind,
                state=plugin.state,
                package=plugin.package,
                version=plugin.version,
                error=plugin.error,
            )
            for plugin in plugins
        ],
        allowed=allowed,
        missing=[name for name in allowed if name not in installed],
    )
