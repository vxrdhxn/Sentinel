"""Kubernetes target URLs."""

import pytest
from pydantic import ValidationError

from backend.app.kubernetes.location import ClusterLocation, parse_cluster_url
from backend.app.targets.models import RepositoryProvider, RepositoryTarget


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("kubernetes://prod", ClusterLocation("prod")),
        ("kubernetes://in-cluster", ClusterLocation("in-cluster")),
        ("kubernetes://prod?namespaces=payments,web", ClusterLocation("prod", ("payments", "web"))),
        ("kubernetes://prod?namespaces=a,a", ClusterLocation("prod", ("a",))),
        (
            "kubernetes://arn%3Aaws%3Aeks%3Aus-east-1%3A1%3Acluster%2Fprod",
            ClusterLocation("arn:aws:eks:us-east-1:1:cluster/prod"),
        ),
    ],
)
def test_valid_urls(url: str, expected: ClusterLocation) -> None:
    assert parse_cluster_url(url) == expected
    assert parse_cluster_url(expected.to_url()) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://prod",
        "kubernetes://",
        "kubernetes://a/b",
        "kubernetes://prod?namespaces=",
        "kubernetes://prod?namespaces=Bad_Name",
        "kubernetes://prod?other=1",
        "kubernetes://prod#x",
        "kubernetes://pr%20od",
    ],
)
def test_invalid_urls(url: str) -> None:
    with pytest.raises(ValueError):
        parse_cluster_url(url)


def test_kubernetes_targets_need_kubernetes_urls_and_only_they_may_use_them() -> None:
    RepositoryTarget(id="prod", provider=RepositoryProvider.KUBERNETES, url="kubernetes://prod")
    with pytest.raises(ValidationError):
        RepositoryTarget(
            id="prod", provider=RepositoryProvider.KUBERNETES, url="https://github.com/a/b"
        )
    with pytest.raises(ValidationError):
        RepositoryTarget(id="prod", provider=RepositoryProvider.GITHUB, url="kubernetes://prod")
    with pytest.raises(ValidationError):
        RepositoryTarget(
            id="prod",
            provider=RepositoryProvider.KUBERNETES,
            url="kubernetes://prod",
            default_branch="main",
        )


def test_a_kubernetes_target_is_neither_local_nor_a_repository() -> None:
    target = RepositoryTarget(
        id="prod", provider=RepositoryProvider.KUBERNETES, url="kubernetes://prod"
    )

    assert target.is_kubernetes
    assert not target.is_local
