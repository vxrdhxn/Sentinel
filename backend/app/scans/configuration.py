"""Scan configuration and scanner selection.

RepositoryTarget + ScanConfiguration -> ScanOrchestrator -> selected Scanner(s) -> ScanResult

A ``ScanConfiguration`` says *which* scanners run against a target and *which* supported
options are enabled. A ``ScannerRegistry`` turns scanner names into ``Scanner`` instances,
so neither the API nor the orchestrator hardcodes scanner selection. This module has no
FastAPI, database, risk-scoring or scanner-implementation logic of its own.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from types import MappingProxyType
from typing import Any
from urllib.parse import urlsplit
from urllib.request import url2pathname

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.aws.scanner import AwsScanner
from backend.app.config import settings
from backend.app.kubernetes.scanner import KubernetesScanner
from backend.app.rules.models import DetectionRule
from backend.app.scanners.base import Scanner
from backend.app.scanners.git.scanner import GitScanner
from backend.app.scanners.liveness import LivenessChecker
from backend.app.scanners.models import ScanInput
from backend.app.targets.models import TARGET_ID_PATTERN, RepositoryTarget, validate_branch_name

SCANNER_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")

GIT_SCANNER = "git"
KUBERNETES_SCANNER = "kubernetes"
AWS_SCANNER = "aws"
DEFAULT_SCANNERS: tuple[str, ...] = (GIT_SCANNER,)

ScannerFactory = Callable[[], Scanner]


class ScanOptions(BaseModel):
    """Scan behaviours that a configuration may enable. Unknown options are rejected."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scan_history: bool = Field(
        default=False,
        description="Scan the full commit history instead of only the current tree",
    )
    branch: str | None = Field(
        default=None,
        description=(
            "Scan this branch instead of the target's default branch (remote targets only). "
            "A branch scan does not verify remediations, since other branches may differ"
        ),
    )

    @field_validator("branch")
    @classmethod
    def validate_branch(cls, value: str | None) -> str | None:
        if value is not None:
            validate_branch_name(value)
        return value


class ScanConfiguration(BaseModel):
    """Which scanners run against a target, and with which options.

    Scanner names are normalized to lowercase and de-duplicated; their order is kept
    and is the order in which the scanners execute.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    target_id: str = Field(..., description="ID of the RepositoryTarget this configuration scans")
    scanners: tuple[str, ...] = Field(default=DEFAULT_SCANNERS, min_length=1)
    options: ScanOptions = Field(default_factory=ScanOptions)

    @field_validator("target_id")
    @classmethod
    def validate_target_id(cls, value: str) -> str:
        if not TARGET_ID_PATTERN.fullmatch(value):
            raise ValueError("target id is not a valid repository target id")
        return value

    @field_validator("scanners", mode="before")
    @classmethod
    def normalize_scanners(cls, value: Any) -> Any:
        if isinstance(value, str):
            raise ValueError("scanners must be a list of scanner names")
        if not isinstance(value, (list, tuple)):
            return value

        normalized: list[str] = []
        for name in value:
            if not isinstance(name, str):
                raise ValueError("scanner names must be strings")
            name = name.strip().lower()
            if not SCANNER_NAME_PATTERN.fullmatch(name):
                raise ValueError(
                    "scanner names must be 1-64 lowercase letters, digits, '_' or '-' "
                    "and start with a letter"
                )
            if name not in normalized:
                normalized.append(name)
        return tuple(normalized)


class ScanConfigurationError(ValueError):
    """Raised when a configuration cannot be applied. Messages never include secrets."""


class UnknownScannerError(ScanConfigurationError):
    def __init__(self, names: tuple[str, ...]) -> None:
        self.names = names
        super().__init__(f"unknown scanner(s): {', '.join(names)}")


class TargetMismatchError(ScanConfigurationError):
    def __init__(self) -> None:
        super().__init__("scan configuration does not belong to the given target")


class SelectedScanner(BaseModel):
    """A scanner chosen by a configuration, together with the name it was selected by."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    name: str
    scanner: Scanner


class ScannerRegistry:
    """Maps scanner names to factories that build ``Scanner`` instances."""

    def __init__(self, factories: Mapping[str, ScannerFactory]) -> None:
        for name in factories:
            if not SCANNER_NAME_PATTERN.fullmatch(name):
                raise ValueError(f"invalid scanner name: {name!r}")
        self._factories: Mapping[str, ScannerFactory] = MappingProxyType(dict(factories))

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._factories))

    def is_registered(self, name: str) -> bool:
        return name in self._factories

    def check(self, configuration: ScanConfiguration) -> None:
        """Raise ``UnknownScannerError`` if ``configuration`` names an unregistered scanner."""
        unknown = tuple(name for name in configuration.scanners if name not in self._factories)
        if unknown:
            raise UnknownScannerError(unknown)

    def select(self, configuration: ScanConfiguration) -> tuple[SelectedScanner, ...]:
        """Build the scanners named by ``configuration``, in configuration order.

        Every name is checked before any scanner is built, so an unknown name fails
        the whole selection.
        """
        self.check(configuration)

        return tuple(
            SelectedScanner(name=name, scanner=self._factories[name]())
            for name in configuration.scanners
        )


def default_scanner_registry() -> ScannerRegistry:
    """Registry of the scanners Sentinel ships with."""
    return ScannerRegistry(
        {
            GIT_SCANNER: GitScanner,
            KUBERNETES_SCANNER: KubernetesScanner,
            AWS_SCANNER: AwsScanner,
        }
    )


def scanner_registry_with_rules(
    load_rules: Callable[[], Sequence[DetectionRule]],
    *,
    plugins: bool = True,
) -> ScannerRegistry:
    """Like ``default_scanner_registry``, with custom detection rules in Git scans (#136).

    ``load_rules`` runs when a scan creates its scanner, so each scan uses the rules that
    are enabled when it starts running. ``plugins``: whether scanner plugins may be used.
    """
    from backend.app.plugins.loader import plugin_registry

    return ScannerRegistry(
        {
            # Scanner plugins first, so a built-in name always wins (the loader refuses
            # plugins named like built-ins anyway).
            **(plugin_registry.scanners() if plugins else {}),
            GIT_SCANNER: lambda: GitScanner(
                custom_rules=load_rules(),
                # Secret validation (#156), when SECRET_VALIDATION_ENABLED is set.
                liveness_checker=LivenessChecker.from_settings(),
            ),
            KUBERNETES_SCANNER: lambda: KubernetesScanner(custom_rules=load_rules()),
            AWS_SCANNER: lambda: AwsScanner(custom_rules=load_rules()),
        }
    )


def for_target(target: RepositoryTarget, configuration: ScanConfiguration) -> ScanConfiguration:
    """The configuration as it applies to ``target``.

    Kubernetes and AWS targets are scanned by the scanner of that name, repositories by the
    others: the default scanner list is translated, and a mismatched one is refused.
    """
    if target.is_repository:
        for name, label in ((KUBERNETES_SCANNER, "Kubernetes"), (AWS_SCANNER, "AWS")):
            if name in configuration.scanners:
                raise ScanConfigurationError(f"the {name} scanner only scans {label} targets")
        return configuration
    if target.is_kubernetes:
        scanner, label = KUBERNETES_SCANNER, "Kubernetes"
        enabled, variable = settings.kubernetes_enabled, "KUBERNETES_ENABLED"
    else:
        scanner, label = AWS_SCANNER, "AWS"
        enabled, variable = settings.aws_enabled, "AWS_ENABLED"
    if not enabled:
        raise ScanConfigurationError(f"{label} scanning is turned off ({variable})")
    if configuration.options.branch is not None or configuration.options.scan_history:
        raise ScanConfigurationError(f"branches and history do not apply to {label} targets")
    if configuration.scanners == DEFAULT_SCANNERS:
        return configuration.model_copy(update={"scanners": (scanner,)})
    if configuration.scanners != (scanner,):
        raise ScanConfigurationError(f"{label} targets are scanned with the {scanner} scanner")
    return configuration


def build_scan_input(target: RepositoryTarget, configuration: ScanConfiguration) -> ScanInput:
    """Translate a target and its configuration into the scanner-facing ``ScanInput``."""
    if configuration.target_id != target.id:
        raise TargetMismatchError()
    if not target.is_repository:
        return ScanInput(target_id=target.id, content="", extra={"repository_url": target.url})

    extra: dict[str, Any] = {
        "repository_url": target.url,
        "scan_history": configuration.options.scan_history,
    }
    if target.is_local:
        if configuration.options.branch is not None:
            raise ScanConfigurationError("a branch can only be chosen for remote targets")
        extra["repository_path"] = _local_path(target.url)
    if configuration.options.branch is not None:
        extra["branch"] = configuration.options.branch
    if target.default_branch is not None:
        extra["default_branch"] = target.default_branch

    return ScanInput(target_id=target.id, content="", extra=extra)


def _local_path(location: str) -> str:
    if location.lower().startswith("file://"):
        return url2pathname(urlsplit(location).path)
    return location
