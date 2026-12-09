"""Kubernetes targets through the API: registration, connection checks and scans."""

import shutil
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import database
from backend.app.api.v1.kubernetes import get_reader_factory
from backend.app.api.v1.scans import get_scanner_registry
from backend.app.config import settings
from backend.app.kubernetes.reader import ClusterConnectionError
from backend.app.kubernetes.scanner import KubernetesScanner
from backend.app.main import app
from backend.app.models.finding import Finding
from backend.app.scans.configuration import ScannerRegistry
from tests.k8s.test_scanner import AWS_KEY, FakeCluster, meta

pytestmark = pytest.mark.usefixtures("admin_user")


@pytest.fixture
def cluster() -> FakeCluster:
    return FakeCluster()


@pytest.fixture
def client(postgres_engine, cluster, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "kubernetes_enabled", True)
    registry = ScannerRegistry({"kubernetes": lambda: KubernetesScanner(reader_factory=cluster)})
    app.dependency_overrides[get_reader_factory] = lambda: cluster
    app.dependency_overrides[get_scanner_registry] = lambda: registry
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_reader_factory, None)
        app.dependency_overrides.pop(get_scanner_registry, None)


def register(client: TestClient, url: str = "kubernetes://prod?namespaces=payments"):  # type: ignore[no-untyped-def]
    return client.post("/api/v1/targets", json={"id": "prod", "provider": "kubernetes", "url": url})


def test_a_cluster_target_is_registered(client: TestClient) -> None:
    response = register(client)

    assert response.status_code == 201, response.text
    assert response.json()["provider"] == "kubernetes"


def test_cluster_targets_are_refused_while_kubernetes_is_off(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "kubernetes_enabled", False)

    response = register(client)

    assert response.status_code == 422
    assert "KUBERNETES_ENABLED" in response.text


def test_the_connection_check_lists_what_a_scan_covers(client: TestClient) -> None:
    register(client, "kubernetes://prod")

    body = client.post("/api/v1/kubernetes/targets/prod/check").json()

    assert body == {
        "ok": True,
        "server_version": "v1.31.0",
        "namespaces": ["payments", "web"],
        "namespace_count": 2,
        "error": None,
    }


def test_a_failed_connection_says_why(client: TestClient, cluster: FakeCluster) -> None:
    register(client)

    def unreachable() -> str:
        raise ClusterConnectionError("could not reach the cluster (ConnectTimeoutError)")

    cluster.version = unreachable  # type: ignore[method-assign]

    body = client.post("/api/v1/kubernetes/targets/prod/check").json()

    assert body["ok"] is False
    assert "could not reach" in body["error"]


def test_the_check_is_only_for_cluster_targets(client: TestClient) -> None:
    assert client.post("/api/v1/kubernetes/targets/missing/check").status_code == 404


def test_contexts_are_listed_from_the_kubeconfig(
    client: TestClient, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    kubeconfig = tmp_path / "config"
    kubeconfig.write_text(
        """
apiVersion: v1
kind: Config
clusters:
- name: c1
  cluster: {server: "https://k8s.example.com"}
users:
- name: u1
  user: {token: "very-secret-token"}
contexts:
- name: staging
  context: {cluster: c1, user: u1}
- name: prod
  context: {cluster: c1, user: u1}
current-context: prod
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "kubeconfig", str(kubeconfig))

    response = client.get("/api/v1/kubernetes/contexts")

    assert response.json() == {
        "enabled": True,
        "contexts": ["prod", "staging"],
        "current": "prod",
        "error": None,
    }
    assert "very-secret-token" not in response.text
    assert "k8s.example.com" not in response.text


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks is not installed")
def test_a_cluster_scan_records_kubernetes_findings(
    client: TestClient, cluster: FakeCluster
) -> None:
    register(client)
    cluster.objects["payments"]["configmaps"].append(
        {"metadata": meta("app"), "data": {"AWS_ACCESS_KEY_ID": AWS_KEY}}
    )

    response = client.post("/api/v1/scans", json={"target_id": "prod"})

    assert response.status_code == 202, response.text
    scan = client.get(f"/api/v1/scans/{response.json()['scan_id']}").json()
    assert scan["status"] == "completed", scan
    assert scan["exposure"] == "internal"
    assert scan["exposure_source"] == "detected"
    with database.SessionLocal() as db:
        [finding] = db.scalars(select(Finding)).all()
        assert finding.source == "kubernetes"
        assert finding.repository == "prod"
        assert finding.file_path == "k8s/payments/configmap/app/data/AWS_ACCESS_KEY_ID"
        assert finding.file_context == "deployment"


def test_a_cluster_target_refuses_git_options(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/api/v1/scans", json={"target_id": "prod", "options": {"scan_history": True}}
    )

    assert response.status_code == 422
    assert "do not apply to Kubernetes" in response.text
