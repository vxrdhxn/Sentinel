"""Secret scanning for Kubernetes clusters.

A cluster target is scanned for four things:

- **ConfigMaps** holding credentials. ConfigMaps are not meant for secrets: anyone who
  may read ConfigMaps (often far more people than may read Secrets) can read them.
- **Workload environment variables** with literal credentials (``env[].value``) in
  Deployments, StatefulSets, DaemonSets, Jobs, CronJobs and bare Pods: they are in plain
  text in the object, readable by anyone who may read the workload. ``valueFrom`` a Secret
  is the right way and is not reported.
- **Secret values leaked into annotations**, most often kubectl's
  ``last-applied-configuration``, which copies the Secret's data in plain text into an
  annotation that ``get``/``describe`` show. Other annotations are scanned too.
- **Stale Secrets**: Secret data that has not changed for ``KUBERNETES_SECRET_MAX_AGE_DAYS``,
  i.e. credentials that are not being rotated.

ConfigMap data, environment values and annotations are written to a private temporary
directory and scanned with Gitleaks (built-in and custom rules), so detection and
confidence work as for Git. Secret values are only held in memory, to fingerprint them
(linking a cluster Secret to the same value leaked in Git) and to read annotations.
Nothing is written back to the cluster.

Finding locations read ``k8s/<namespace>/<kind>/<name>/<part>``; stale Secrets use
``k8s-secrets/<namespace>/<name>/<key>``.
"""

from __future__ import annotations

import base64
import json
import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from backend.app.analysis.context import value_fingerprint
from backend.app.config import settings
from backend.app.kubernetes.location import ClusterLocation, parse_cluster_url
from backend.app.kubernetes.reader import ClusterReader, KubeClusterReader, Obj
from backend.app.rules.models import DetectionRule
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scanners.texts import ScannedText, scan_texts

logger = logging.getLogger(__name__)

SCANNER_NAME = "kubernetes"
LAST_APPLIED = "kubectl.kubernetes.io/last-applied-configuration"
ANNOTATION_LEAK_RULE = "k8s-secret-in-annotation"
STALE_SECRET_RULE = "k8s-stale-secret"
# A stale Secret is stored correctly; the finding is about rotation, not exposure.
STALE_CONFIDENCE = 0.5
MAX_VALUE_BYTES = 1024 * 1024

# Secrets Kubernetes or tools manage and rotate themselves.
_SKIPPED_SECRET_TYPES = frozenset(
    {
        "kubernetes.io/service-account-token",
        "helm.sh/release.v1",
        "bootstrap.kubernetes.io/token",
    }
)
_SECRET_TYPES = {
    "kubernetes.io/tls": RawSecretType.PRIVATE_KEY,
    "kubernetes.io/ssh-auth": RawSecretType.PRIVATE_KEY,
    "kubernetes.io/basic-auth": RawSecretType.GENERIC_PASSWORD,
    "kubernetes.io/dockerconfigjson": RawSecretType.UNKNOWN,
    "kubernetes.io/dockercfg": RawSecretType.UNKNOWN,
}

ReaderFactory = Callable[[ClusterLocation], ClusterReader]


def _name(obj: Obj) -> str:
    return str((obj.get("metadata") or {}).get("name") or "unnamed")


def _pod_spec(obj: Obj) -> Obj:
    kind = obj.get("kind")
    spec = obj.get("spec") or {}
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        return ((spec.get("jobTemplate") or {}).get("spec") or {}).get("template", {}).get(
            "spec"
        ) or {}
    return (spec.get("template") or {}).get("spec") or {}


def _decode(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return base64.b64decode(value, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def last_changed(secret: Obj) -> datetime | None:
    """When the Secret was created or last written, from its managed fields."""
    metadata = secret.get("metadata") or {}
    times = [_parse_time(metadata.get("creationTimestamp"))]
    times += [_parse_time(entry.get("time")) for entry in metadata.get("managedFields") or []]
    known = [item for item in times if item is not None]
    return max(known) if known else None


class KubernetesScanner:
    def __init__(
        self,
        reader_factory: ReaderFactory | None = None,
        custom_rules: Sequence[DetectionRule] = (),
        gitleaks_path: str | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._reader_factory = reader_factory or KubeClusterReader
        self._custom_rules = tuple(custom_rules)
        self._gitleaks_path = gitleaks_path
        self._clock = clock or (lambda: datetime.now(UTC))

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        location = parse_cluster_url(str(scan_input.extra.get("repository_url", "")))
        reader = self._reader_factory(location)
        namespaces = list(location.namespaces) or reader.namespaces()

        texts: list[ScannedText] = []
        results: list[ScanResult] = []
        for namespace in namespaces:
            for config_map in reader.config_maps(namespace):
                texts += self._config_map_texts(namespace, config_map)
            for workload in reader.workloads(namespace):
                texts += self._workload_texts(namespace, workload)
            secrets = reader.secrets(namespace)
            for secret in secrets or []:
                texts += self._annotation_texts(namespace, "secret", secret)
                results += self._secret_results(scan_input, namespace, secret)

        results += scan_texts(
            texts,
            target_id=scan_input.target_id,
            scanner_name=SCANNER_NAME,
            custom_rules=self._custom_rules,
            gitleaks_path=self._gitleaks_path,
        )
        return results

    # What Gitleaks reads

    def _config_map_texts(self, namespace: str, config_map: Obj) -> list[ScannedText]:
        base = f"k8s/{namespace}/configmap/{_name(config_map)}"
        texts = [
            ScannedText(f"{base}/data/{key}", f"{key}={value}" if "\n" not in value else value)
            for key, value in (config_map.get("data") or {}).items()
            if isinstance(value, str) and len(value) <= MAX_VALUE_BYTES
        ]
        return texts + self._annotation_texts(namespace, "configmap", config_map)

    def _workload_texts(self, namespace: str, workload: Obj) -> list[ScannedText]:
        metadata = workload.get("metadata") or {}
        kind = str(workload.get("kind", "Pod"))
        if kind == "Pod" and metadata.get("ownerReferences"):
            return []  # covered by the controller that created it
        base = f"k8s/{namespace}/{kind.lower()}/{_name(workload)}"
        spec = _pod_spec(workload)
        texts = []
        for group in ("initContainers", "containers", "ephemeralContainers"):
            for container in spec.get(group) or []:
                for variable in container.get("env") or []:
                    value = variable.get("value")
                    if isinstance(value, str) and value and len(value) <= MAX_VALUE_BYTES:
                        texts.append(
                            ScannedText(
                                f"{base}/env/{container.get('name', 'container')}/"
                                f"{variable.get('name', 'VAR')}",
                                f"{variable.get('name', 'VAR')}={value}",
                            )
                        )
        return texts + self._annotation_texts(namespace, kind.lower(), workload)

    def _annotation_texts(self, namespace: str, kind: str, obj: Obj) -> list[ScannedText]:
        annotations = (obj.get("metadata") or {}).get("annotations") or {}
        base = f"k8s/{namespace}/{kind}/{_name(obj)}/annotations"
        return [
            ScannedText(f"{base}/{key}", f"{key}={value}")
            for key, value in annotations.items()
            # A Secret's last-applied copy is read as structured data instead.
            if isinstance(value, str)
            and len(value) <= MAX_VALUE_BYTES
            and not (kind == "secret" and key == LAST_APPLIED)
        ]

    # Secret objects

    def _secret_results(
        self, scan_input: ScanInput, namespace: str, secret: Obj
    ) -> list[ScanResult]:
        secret_type = str(secret.get("type") or "Opaque")
        if secret_type in _SKIPPED_SECRET_TYPES:
            return []
        name = _name(secret)
        raw_type = _SECRET_TYPES.get(secret_type, RawSecretType.UNKNOWN)
        results = []

        applied = (secret.get("metadata") or {}).get("annotations", {}).get(LAST_APPLIED)
        if isinstance(applied, str):
            results += [
                self._result(
                    scan_input,
                    f"k8s/{namespace}/secret/{name}/annotations/{LAST_APPLIED}/{key}",
                    raw_type,
                    ANNOTATION_LEAK_RULE,
                    1.0,
                    value,
                )
                for key, value in _applied_values(applied).items()
            ]

        changed = last_changed(secret)
        max_age = timedelta(days=settings.kubernetes_secret_max_age_days)
        if changed is not None and self._clock() - changed > max_age:
            for key, encoded in (secret.get("data") or {}).items():
                results.append(
                    self._result(
                        scan_input,
                        f"k8s-secrets/{namespace}/{name}/{key}",
                        raw_type,
                        STALE_SECRET_RULE,
                        STALE_CONFIDENCE,
                        _decode(encoded),
                        committed_at=changed,
                    )
                )
        return results

    @staticmethod
    def _result(
        scan_input: ScanInput,
        location: str,
        secret_type: RawSecretType,
        rule: str,
        confidence: float,
        value: str | None,
        committed_at: datetime | None = None,
    ) -> ScanResult:
        return ScanResult(
            secret_type=secret_type,
            source=scan_input.target_id,
            location=location,
            confidence=confidence,
            metadata=ScannerMetadata(scanner_name=SCANNER_NAME, detection_method=rule),
            present_in_current_tree=True,
            committed_at=committed_at,
            value_fingerprint=value_fingerprint(value),
        )


def _applied_values(applied: str) -> dict[str, str | None]:
    """Secret values in a last-applied-configuration annotation, by key."""
    try:
        config = json.loads(applied)
    except json.JSONDecodeError:
        return {}
    if not isinstance(config, dict):
        return {}
    values: dict[str, str | None] = {}
    for key, value in (config.get("data") or {}).items():
        values[str(key)] = _decode(value)
    for key, value in (config.get("stringData") or {}).items():
        values[str(key)] = value if isinstance(value, str) else None
    return values
