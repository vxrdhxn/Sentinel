"""The boto3 reader against moto's simulated AWS: no account and no network needed."""

import json
from collections.abc import Iterator
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from backend.app.aws.location import AwsLocation
from backend.app.aws.reader import AwsAccessDenied, AwsConnectionError, BotoAwsReader, _aws_errors

REGION = "us-east-1"


@pytest.fixture(autouse=True)
def aws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """A simulated account, isolated from any real AWS configuration of this machine."""
    for name in ("AWS_PROFILE", "AWS_DEFAULT_PROFILE", "AWS_REGION", "AWS_DEFAULT_REGION"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "credentials"))
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    with mock_aws():
        yield


def reader(**location: tuple[str, ...]) -> BotoAwsReader:
    return BotoAwsReader(AwsLocation("default", **{"regions": (REGION,), **location}))


def test_identity_and_regions() -> None:
    assert reader().identity().account == "123456789012"
    assert reader().regions() == (REGION,)
    with pytest.raises(AwsConnectionError, match="no region"):
        BotoAwsReader(AwsLocation("default")).regions()


def test_only_active_access_keys_are_listed() -> None:
    iam = boto3.client("iam", region_name=REGION)
    iam.create_user(UserName="ci")
    active = iam.create_access_key(UserName="ci")["AccessKey"]["AccessKeyId"]
    inactive = iam.create_access_key(UserName="ci")["AccessKey"]["AccessKeyId"]
    iam.update_access_key(UserName="ci", AccessKeyId=inactive, Status="Inactive")

    [key] = reader().access_keys()

    assert (key.user, key.key_id) == ("ci", active)
    assert key.created.tzinfo is not None
    assert reader().root_has_access_keys() is False


def test_secrets_are_listed_and_read() -> None:
    client = boto3.client("secretsmanager", region_name=REGION)
    client.create_secret(
        Name="prod/db",
        SecretString="s3cret",
        Description="database",
        Tags=[{"Key": "team", "Value": "payments"}],
    )

    [entry] = reader().secrets(REGION)

    assert entry.name == "prod/db"
    assert entry.description == "database"
    assert entry.tags == {"team": "payments"}
    assert entry.managed is False
    assert entry.last_changed is not None
    assert reader().secret_value(REGION, entry.arn) == "s3cret"


def test_objects_are_listed_and_read() -> None:
    s3 = boto3.client("s3", region_name=REGION)
    s3.create_bucket(Bucket="app-config")
    s3.create_bucket(Bucket="other")
    s3.put_object(Bucket="app-config", Key="a/app.env", Body=b"KEY=1")

    assert sorted(reader().buckets()) == ["app-config", "other"]
    assert reader(buckets=("other",)).buckets() == ["other"]
    [item] = reader().objects("app-config")
    assert (item.key, item.size, item.storage_class) == ("a/app.env", 5, "STANDARD")
    assert reader().object_bytes("app-config", "a/app.env") == b"KEY=1"
    with pytest.raises(AwsConnectionError, match="NoSuchBucket"):
        list(reader().objects("missing"))


def test_public_buckets_are_recognised_unless_access_is_blocked() -> None:
    s3 = boto3.client("s3", region_name=REGION)
    for name in ("private", "public", "blocked"):
        s3.create_bucket(Bucket=name)
    for name in ("public", "blocked"):
        s3.delete_public_access_block(Bucket=name)
        s3.put_bucket_acl(Bucket=name, ACL="public-read")
    s3.put_public_access_block(
        Bucket="blocked",
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )

    assert {name: reader().is_public(name) for name in ("private", "public", "blocked")} == {
        "private": False,
        "public": True,
        "blocked": False,
    }


def test_an_unknown_profile_is_a_clear_error() -> None:
    with pytest.raises(AwsConnectionError, match="ProfileNotFound"):
        BotoAwsReader(AwsLocation("nope"))


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("AccessDenied", AwsAccessDenied),
        ("ExpiredToken", AwsConnectionError),
        ("InternalError", AwsConnectionError),
    ],
)
def test_errors_carry_the_code_and_no_details(code: str, expected: type[Exception]) -> None:
    with pytest.raises(expected) as caught, _aws_errors():
        raise ClientError({"Error": {"Code": code, "Message": "user secret-details"}}, "ListUsers")
    assert code in str(caught.value)
    assert "secret-details" not in str(caught.value)


def test_the_documented_policy_only_reads() -> None:
    policy = json.loads(Path("deploy/aws/sentinel-scanner-policy.json").read_text("utf-8"))
    actions = []
    for statement in policy["Statement"]:
        listed = statement["Action"]
        actions += [listed] if isinstance(listed, str) else listed
    assert actions
    assert all(action.split(":")[1].startswith(("List", "Get")) for action in actions)
    assert "secretsmanager:GetSecretValue" not in actions
