"""Kubernetes secret scanning with a fake cluster and real Gitleaks."""

import base64
import json
import shutil
from datetime import UTC, datetime

import pytest

from backend.app.kubernetes.location import ClusterLocation
from backend.app.kubernetes.scanner import (
    ANNOTATION_LEAK_RULE,
    LAST_APPLIED,
    STALE_SECRET_RULE,
    KubernetesScanner,
    last_changed,
)
from backend.app.scanners.models import RawSecretType, ScanInput

pytestmark = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)

NOW = datetime(2026, 12, 9, tzinfo=UTC)
AWS_KEY = "AKIA" + "Z3MSJV4WWNKWW5FD"
GITHUB_TOKEN = "ghp_" + "Zk3Rp9QwXy7Lm2Nv5Bt8Hs4Jd6Fg1Ka0Ce3Wx"
B64 = lambda value: base64.b64encode(value.encode()).decode()  # noqa: E731


def meta(name: str, **extra: object) -> dict:
    return {"name": name, "creationTimestamp": "2026-12-01T00:00:00Z", **extra}


class FakeCluster:
    def __init__(self) -> None:
        self.namespace_list = ["payments", "web"]
        self.objects: dict[str, dict[str, list]] = {
            "payments": {"configmaps": [], "secrets": [], "workloads": []},
            "web": {"configmaps": [], "secrets": [], "workloads": []},
        }
        self.secrets_forbidden = False
        self.locations: list[ClusterLocation] = []

    def __call__(self, location: ClusterLocation) -> "FakeCluster":
        self.locations.append(location)
        return self

    def version(self) -> str:
        return "v1.31.0"

    def namespaces(self) -> list[str]:
        return list(self.namespace_list)

    def config_maps(self, namespace: str) -> list[dict]:
        return self.objects[namespace]["configmaps"]

    def secrets(self, namespace: str) -> list[dict] | None:
        return None if self.secrets_forbidden else self.objects[namespace]["secrets"]

    def workloads(self, namespace: str) -> list[dict]:
        return self.objects[namespace]["workloads"]


@pytest.fixture
def cluster() -> FakeCluster:
    return FakeCluster()


def scan(cluster: FakeCluster, url: str = "kubernetes://prod") -> list:
    scanner = KubernetesScanner(reader_factory=cluster, clock=lambda: NOW)
    return scanner.scan(ScanInput(target_id="prod", content="", extra={"repository_url": url}))


def by_location(results: list) -> dict:
    return {result.location: result for result in results}


def test_credentials_in_a_config_map_are_found(cluster: FakeCluster) -> None:
    cluster.objects["payments"]["configmaps"].append(
        {
            "metadata": meta("app-config"),
            "data": {"AWS_ACCESS_KEY_ID": AWS_KEY, "LOG_LEVEL": "info"},
        }
    )

    [result] = scan(cluster)

    assert result.location == "k8s/payments/configmap/app-config/data/AWS_ACCESS_KEY_ID:1"
    assert result.secret_type is RawSecretType.AWS_KEY
    assert result.metadata.scanner_name == "kubernetes"
    assert result.value_fingerprint is not None
    assert AWS_KEY not in result.model_dump_json()


def test_multi_line_config_files_keep_their_line_numbers(cluster: FakeCluster) -> None:
    config = "server:\n  port: 8080\naws:\n  key: " + AWS_KEY + "\n"
    cluster.objects["web"]["configmaps"].append(
        {"metadata": meta("files"), "data": {"application.yaml": config}}
    )

    [result] = scan(cluster)

    assert result.location == "k8s/web/configmap/files/data/application.yaml:4"


def test_literal_env_values_in_workloads_are_found(cluster: FakeCluster) -> None:
    container = {
        "name": "api",
        "env": [
            {"name": "GITHUB_TOKEN", "value": GITHUB_TOKEN},
            {"name": "DB_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "db", "key": "pw"}}},
        ],
    }
    cluster.objects["payments"]["workloads"] += [
        {
            "kind": "Deployment",
            "metadata": meta("api"),
            "spec": {"template": {"spec": {"containers": [container]}}},
        },
        {
            "kind": "CronJob",
            "metadata": meta("report"),
            "spec": {
                "jobTemplate": {"spec": {"template": {"spec": {"initContainers": [container]}}}}
            },
        },
        # A pod owned by a controller is covered by that controller.
        {
            "kind": "Pod",
            "metadata": meta("api-123", ownerReferences=[{"kind": "ReplicaSet"}]),
            "spec": {"containers": [container]},
        },
    ]

    results = by_location(scan(cluster))

    assert set(results) == {
        "k8s/payments/deployment/api/env/api/GITHUB_TOKEN:1",
        "k8s/payments/cronjob/report/env/api/GITHUB_TOKEN:1",
    }
    assert {item.secret_type for item in results.values()} == {RawSecretType.GITHUB_TOKEN}


def test_secret_values_copied_into_last_applied_configuration_are_found(
    cluster: FakeCluster,
) -> None:
    applied = json.dumps(
        {
            "kind": "Secret",
            "data": {"password": B64("hunter2-but-longer")},
            "stringData": {"token": "plain-token"},
        }
    )
    cluster.objects["payments"]["secrets"].append(
        {
            "metadata": meta("db", annotations={LAST_APPLIED: applied}),
            "type": "kubernetes.io/basic-auth",
            "data": {"password": B64("hunter2-but-longer")},
        }
    )

    results = by_location(scan(cluster))

    leak = results[f"k8s/payments/secret/db/annotations/{LAST_APPLIED}/password"]
    assert leak.metadata.detection_method == ANNOTATION_LEAK_RULE
    assert leak.confidence == 1.0
    assert leak.secret_type is RawSecretType.GENERIC_PASSWORD
    assert f"k8s/payments/secret/db/annotations/{LAST_APPLIED}/token" in results


def test_stale_secrets_are_reported_per_key_with_a_value_fingerprint(cluster: FakeCluster) -> None:
    old = meta(
        "api-keys",
        creationTimestamp="2025-01-01T00:00:00Z",
        managedFields=[{"time": "2025-06-01T00:00:00Z"}],
    )
    fresh = meta(
        "rotated",
        creationTimestamp="2025-01-01T00:00:00Z",
        managedFields=[{"time": "2026-12-01T00:00:00Z"}],
    )
    cluster.objects["web"]["secrets"] += [
        {"metadata": old, "type": "Opaque", "data": {"a": B64("value-a"), "b": B64("value-b")}},
        {"metadata": fresh, "type": "Opaque", "data": {"c": B64("value-c")}},
        {
            "metadata": old,
            "type": "kubernetes.io/service-account-token",
            "data": {"token": B64("t")},
        },
    ]

    results = [
        item for item in scan(cluster) if item.metadata.detection_method == STALE_SECRET_RULE
    ]

    assert sorted(item.location for item in results) == [
        "k8s-secrets/web/api-keys/a",
        "k8s-secrets/web/api-keys/b",
    ]
    assert results[0].confidence == 0.5
    assert results[0].committed_at == datetime(2025, 6, 1, tzinfo=UTC)
    assert results[0].value_fingerprint != results[1].value_fingerprint


def test_annotations_are_scanned_too(cluster: FakeCluster) -> None:
    cluster.objects["web"]["configmaps"].append(
        {"metadata": meta("cfg", annotations={"example.com/aws-key": AWS_KEY}), "data": {}}
    )

    [result] = scan(cluster)

    assert result.location == "k8s/web/configmap/cfg/annotations/example.com/aws-key:1"


def test_listed_namespaces_limit_the_scan(cluster: FakeCluster) -> None:
    cluster.objects["web"]["configmaps"].append({"metadata": meta("x"), "data": {"K": AWS_KEY}})

    assert scan(cluster, "kubernetes://prod?namespaces=payments") == []
    assert cluster.locations[-1] == ClusterLocation("prod", ("payments",))


def test_forbidden_secrets_are_skipped(cluster: FakeCluster) -> None:
    cluster.secrets_forbidden = True
    cluster.objects["web"]["configmaps"].append({"metadata": meta("x"), "data": {"KEY": AWS_KEY}})

    assert len(scan(cluster)) == 1


def test_last_changed_uses_the_latest_managed_field_time() -> None:
    secret = {
        "metadata": meta(
            "s",
            creationTimestamp="2025-03-01T00:00:00Z",
            managedFields=[{"time": "2026-01-01T00:00:00Z"}, {"time": None}],
        )
    }

    assert last_changed(secret) == datetime(2026, 1, 1, tzinfo=UTC)
    assert last_changed({"metadata": {}}) is None
