"""Scans by people who do not run the server never use what belongs to it."""

from uuid import uuid4

import pytest
from pydantic import SecretStr

from backend.app.api.v1 import scans
from backend.app.config import settings
from backend.app.integrations.service import CompositeNotifier
from backend.app.plugins.loader import plugin_registry
from backend.app.scans.configuration import ScanConfiguration, ScanConfigurationError
from backend.app.scans.orchestrator import ScanOrchestrator
from backend.app.targets.models import RepositoryTarget
from backend.app.webhooks.notifier import WebhookNotifier
from tests.auth_helpers import make_workspace


@pytest.mark.parametrize(
    ("provider", "url"),
    [("generic_git", "/srv/app"), ("kubernetes", "kubernetes://prod"), ("aws", "aws://default")],
)
def test_the_scan_itself_refuses_too(monkeypatch, provider, url) -> None:  # type: ignore[no-untyped-def]
    """Even if such a target were in their workspace."""
    monkeypatch.setattr(settings, "kubernetes_enabled", True)
    monkeypatch.setattr(settings, "aws_enabled", True)
    orchestrator = ScanOrchestrator(allowed_base_dirs=["/srv"], server_access=False)
    target = RepositoryTarget(id="t", provider=provider, url=url)

    with pytest.raises(ScanConfigurationError, match="only remote repositories"):
        orchestrator.check_configuration(target, ScanConfiguration(target_id="t"))


def test_the_private_repository_token_is_only_for_the_servers_workspace(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "scan_remote_token", SecretStr("gh-secret"))

    assert ScanOrchestrator(server_access=False)._cloner._token is None
    assert ScanOrchestrator(server_access=True)._cloner._token is not None


def test_plugins_are_only_for_the_servers_workspace(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(plugin_registry, "scanners", lambda: {"extra": object})
    monkeypatch.setattr(plugin_registry, "notifiers", lambda: [object()])
    stranger = make_workspace(uuid4(), server_access=False)
    server = make_workspace()

    assert not scans.get_scanner_registry(stranger).is_registered("extra")
    assert scans.get_scanner_registry(server).is_registered("extra")
    assert isinstance(scans.get_scan_notifier(stranger), WebhookNotifier)
    assert isinstance(scans.get_scan_notifier(server), CompositeNotifier)
