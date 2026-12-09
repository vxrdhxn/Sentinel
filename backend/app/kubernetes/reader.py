"""Reading a cluster's objects through the Kubernetes API, as plain JSON-like dicts.

``ClusterReader`` is what the scanner needs; ``KubeClusterReader`` implements it with
the official client and the server's kubeconfig, and tests use a fake. Only list and
version calls are made: Sentinel never changes anything in a cluster.

Reading Secrets needs RBAC permission to list them. Without it, the scan reports the
other kinds and skips Secrets (``SecretsForbidden`` is not raised to the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from typing import Any, Protocol

from backend.app.config import settings
from backend.app.kubernetes.location import ClusterLocation

logger = logging.getLogger(__name__)

Obj = dict[str, Any]

WORKLOAD_KINDS = ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "Pod")


class ClusterConnectionError(Exception):
    """The cluster could not be reached or refused the credentials. Safe to show."""


class ClusterReader(Protocol):
    def version(self) -> str: ...

    def namespaces(self) -> list[str]: ...

    def config_maps(self, namespace: str) -> list[Obj]: ...

    def secrets(self, namespace: str) -> list[Obj] | None:
        """Secrets in ``namespace``, or None when the credentials may not list them."""
        ...

    def workloads(self, namespace: str) -> list[Obj]:
        """Deployments, StatefulSets, DaemonSets, Jobs, CronJobs and bare Pods, with kind."""
        ...


class KubeClusterReader:
    """``ClusterReader`` backed by the official Kubernetes client."""

    def __init__(self, location: ClusterLocation) -> None:
        # Imported here: the client is only needed when a cluster is actually scanned.
        from kubernetes import client, config
        from kubernetes.config.config_exception import ConfigException

        try:
            if location.in_cluster:
                configuration = client.Configuration()
                config.load_incluster_config(client_configuration=configuration)
                api_client = client.ApiClient(configuration)
            else:
                api_client = config.new_client_from_config(
                    config_file=settings.kubeconfig or None,
                    context=location.context,
                    persist_config=False,
                )
        except (ConfigException, OSError, ValueError, TypeError) as exc:
            logger.warning("Kubernetes configuration failed (%s)", type(exc).__name__)
            raise ClusterConnectionError(
                f"no usable kubeconfig context {location.context!r}"
                if not location.in_cluster
                else "not running inside a cluster"
            ) from None
        self._api = api_client
        self._core = client.CoreV1Api(api_client)
        self._apps = client.AppsV1Api(api_client)
        self._batch = client.BatchV1Api(api_client)
        self._version = client.VersionApi(api_client)
        self._timeout = settings.kubernetes_timeout_seconds
        self._limit = settings.kubernetes_max_objects

    def _call(self, method: Callable[..., Any], *args: Any) -> Iterator[Obj]:
        from kubernetes.client.exceptions import ApiException
        from urllib3.exceptions import HTTPError

        token: str | None = None
        read = 0
        while True:
            kwargs: dict[str, Any] = {"limit": min(500, self._limit - read)}
            if token:
                kwargs["_continue"] = token
            try:
                page = method(*args, _request_timeout=self._timeout, **kwargs)
            except ApiException as exc:
                if exc.status in (401, 403):
                    raise PermissionError(exc.status) from None
                raise ClusterConnectionError(f"the cluster answered HTTP {exc.status}") from None
            except (HTTPError, OSError) as exc:
                raise ClusterConnectionError(
                    f"could not reach the cluster ({type(exc).__name__})"
                ) from None
            data = self._api.sanitize_for_serialization(page)
            for item in data.get("items") or []:
                read += 1
                yield item
            token = (data.get("metadata") or {}).get("continue")
            if not token or read >= self._limit:
                return

    def version(self) -> str:
        from kubernetes.client.exceptions import ApiException
        from urllib3.exceptions import HTTPError

        try:
            info = self._version.get_code(_request_timeout=self._timeout)
        except ApiException as exc:
            raise ClusterConnectionError(f"the cluster answered HTTP {exc.status}") from None
        except (HTTPError, OSError) as exc:
            raise ClusterConnectionError(
                f"could not reach the cluster ({type(exc).__name__})"
            ) from None
        return str(info.git_version)

    def namespaces(self) -> list[str]:
        try:
            return [item["metadata"]["name"] for item in self._call(self._core.list_namespace)]
        except PermissionError:
            raise ClusterConnectionError(
                "the credentials may not list namespaces; list them in the target URL"
            ) from None

    def config_maps(self, namespace: str) -> list[Obj]:
        return self._list(self._core.list_namespaced_config_map, namespace)

    def secrets(self, namespace: str) -> list[Obj] | None:
        try:
            return list(self._call(self._core.list_namespaced_secret, namespace))
        except PermissionError:
            logger.info("Not allowed to list Secrets in a namespace; skipping them")
            return None

    def workloads(self, namespace: str) -> list[Obj]:
        sources = (
            ("Deployment", self._apps.list_namespaced_deployment),
            ("StatefulSet", self._apps.list_namespaced_stateful_set),
            ("DaemonSet", self._apps.list_namespaced_daemon_set),
            ("Job", self._batch.list_namespaced_job),
            ("CronJob", self._batch.list_namespaced_cron_job),
            ("Pod", self._core.list_namespaced_pod),
        )
        found: list[Obj] = []
        for kind, method in sources:
            for item in self._list(method, namespace):
                found.append({**item, "kind": kind})
        return found

    def _list(self, method: Callable[..., Any], namespace: str) -> list[Obj]:
        try:
            return list(self._call(method, namespace))
        except PermissionError:
            return []
