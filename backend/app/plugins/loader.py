"""Plugins: scanners and scan notifiers from installed Python packages.

A package adds to Sentinel through entry points:

    [project.entry-points."sentinel.scanners"]
    env-files = "my_package.scanner:EnvFileScanner"     # a factory: () -> Scanner

    [project.entry-points."sentinel.notifiers"]
    chat = "my_package.notify:ChatNotifier"            # a factory: () -> ScanNotifier

A plugin runs inside the API with its permissions, so nothing loads unless its name is
listed in ``PLUGINS`` (comma-separated). Names follow the scanner-name rules and cannot
replace built-in scanners. A plugin that fails to load is reported (``GET /api/v1/plugins``
and the logs) and left out; Sentinel keeps working without it.

Scanner plugins are selected by name like built-in scanners (``"scanners": ["git",
"env-files"]``) and receive the same ``ScanInput`` (``extra["repository_path"]`` is the
checkout). They return ``ScanResult`` objects, or dicts of the same shape.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import EntryPoint, entry_points
from typing import Any

from backend.app.config import settings

logger = logging.getLogger(__name__)

SCANNER_GROUP = "sentinel.scanners"
NOTIFIER_GROUP = "sentinel.notifiers"
BUILT_IN_SCANNERS = frozenset({"git", "kubernetes", "aws"})


class PluginKind(StrEnum):
    SCANNER = "scanner"
    NOTIFIER = "notifier"


class PluginState(StrEnum):
    LOADED = "loaded"
    FAILED = "failed"
    AVAILABLE = "available"
    """Installed, but not listed in PLUGINS."""


@dataclass(frozen=True)
class Plugin:
    name: str
    kind: PluginKind
    state: PluginState
    package: str | None
    version: str | None
    error: str | None = None
    factory: Callable[[], Any] | None = None


_GROUPS = {SCANNER_GROUP: PluginKind.SCANNER, NOTIFIER_GROUP: PluginKind.NOTIFIER}


def allowed_names() -> frozenset[str]:
    return frozenset(item.strip() for item in settings.plugins.split(",") if item.strip())


def _load(entry: EntryPoint, kind: PluginKind, allowed: frozenset[str]) -> Plugin:
    from backend.app.scans.configuration import SCANNER_NAME_PATTERN

    package = entry.dist.name if entry.dist is not None else None
    version = entry.dist.version if entry.dist is not None else None

    def failed(reason: str) -> Plugin:
        logger.warning("Plugin %s (%s) not loaded: %s", entry.name, kind.value, reason)
        return Plugin(entry.name, kind, PluginState.FAILED, package, version, reason)

    if entry.name not in allowed:
        return Plugin(entry.name, kind, PluginState.AVAILABLE, package, version)
    if not SCANNER_NAME_PATTERN.fullmatch(entry.name):
        return failed("invalid name: use 1-64 lowercase letters, digits, '_' or '-'")
    if kind is PluginKind.SCANNER and entry.name in BUILT_IN_SCANNERS:
        return failed("a plugin cannot replace a built-in scanner")
    try:
        factory = entry.load()
    except Exception as exc:  # noqa: BLE001 - any import problem leaves the plugin out
        return failed(f"import failed ({type(exc).__name__})")
    if not callable(factory):
        return failed("the entry point is not callable")
    logger.info("Plugin %s (%s) loaded from %s %s", entry.name, kind.value, package, version)
    return Plugin(entry.name, kind, PluginState.LOADED, package, version, None, factory)


class PluginRegistry:
    """Discovers plugins once per process; ``reload`` re-reads entry points (tests)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._plugins: list[Plugin] | None = None

    def plugins(self) -> list[Plugin]:
        with self._lock:
            if self._plugins is None:
                self._plugins = self._discover()
            return list(self._plugins)

    def reload(self) -> None:
        with self._lock:
            self._plugins = None

    def scanners(self) -> dict[str, Callable[[], Any]]:
        return {
            plugin.name: plugin.factory
            for plugin in self.plugins()
            if plugin.kind is PluginKind.SCANNER
            and plugin.state is PluginState.LOADED
            and plugin.factory is not None
        }

    def notifiers(self) -> list[Any]:
        """A fresh instance of each loaded notifier plugin. Broken factories are skipped."""
        built = []
        for plugin in self.plugins():
            if plugin.kind is not PluginKind.NOTIFIER or plugin.factory is None:
                continue
            try:
                built.append(plugin.factory())
            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "Notifier plugin %s failed to start (%s)", plugin.name, type(exc).__name__
                )
        return built

    @staticmethod
    def _discover() -> list[Plugin]:
        allowed = allowed_names()
        found: list[Plugin] = []
        seen: set[tuple[PluginKind, str]] = set()
        for group, kind in _GROUPS.items():
            for entry in sorted(entry_points(group=group), key=lambda item: item.name):
                if (kind, entry.name) in seen:
                    found.append(
                        Plugin(entry.name, kind, PluginState.FAILED, None, None, "duplicate name")
                    )
                    continue
                seen.add((kind, entry.name))
                found.append(_load(entry, kind, allowed))
        missing = allowed - {plugin.name for plugin in found}
        for name in sorted(missing):
            logger.warning("Plugin %s is listed in PLUGINS but not installed", name)
        return found


plugin_registry = PluginRegistry()
