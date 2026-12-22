import pytest
from pydantic import ValidationError

from backend.app.aws.location import AwsLocation, parse_aws_url
from backend.app.targets.models import RepositoryProvider, RepositoryTarget


@pytest.mark.parametrize(
    ("url", "location"),
    [
        ("aws://default", AwsLocation("default")),
        ("aws://security%20audit", AwsLocation("security audit")),
        (
            "aws://prod?regions=us-east-1,us-gov-west-1&buckets=app-config,logs.example",
            AwsLocation("prod", ("us-east-1", "us-gov-west-1"), ("app-config", "logs.example")),
        ),
    ],
)
def test_aws_urls_are_parsed_and_rebuilt(url: str, location: AwsLocation) -> None:
    assert parse_aws_url(url) == location
    assert location.to_url() == url


@pytest.mark.parametrize(
    "url",
    [
        "https://aws.amazon.com",
        "aws://",
        "aws://a/b",
        "aws://key:secret@prod",
        "aws://prod?regions=",
        "aws://prod?regions=Virginia",
        "aws://prod?buckets=Bad_Bucket",
        "aws://prod?token=x",
        "aws://prod?regions=us-east-1&regions=us-east-2",
        "aws://a%00b",
        "aws://" + "x" * 129,
    ],
)
def test_bad_aws_urls_are_refused(url: str) -> None:
    with pytest.raises(ValueError):
        parse_aws_url(url)


def test_only_aws_targets_use_aws_urls() -> None:
    target = RepositoryTarget(id="a", provider=RepositoryProvider.AWS, url="aws://default")
    assert target.is_aws and not target.is_local and not target.is_repository
    for provider, url, branch in (
        ("github", "aws://default", None),
        ("kubernetes", "aws://default", None),
        ("aws", "https://github.com/a/b", None),
        ("aws", "aws://default", "main"),
    ):
        with pytest.raises(ValidationError):
            RepositoryTarget(id="a", provider=provider, url=url, default_branch=branch)
