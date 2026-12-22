"""Reading an AWS account: IAM access keys, Secrets Manager secrets and S3 objects.

``AwsReader`` is what the scanner needs; ``BotoAwsReader`` implements it with boto3 and
the server's AWS configuration, and tests use a fake or moto. Only list, get and describe
calls are made: Sentinel never changes anything in an account. The permissions needed are
in ``deploy/aws/sentinel-scanner-policy.json``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from backend.app.aws.location import DEFAULT_PROFILE, AwsLocation
from backend.app.config import settings
from backend.app.scanners.base import ScannerError

logger = logging.getLogger(__name__)

_DENIED = frozenset(
    {
        "403",
        "AccessDenied",
        "AccessDeniedException",
        "AllAccessDisabled",
        "AuthorizationError",
        "UnauthorizedOperation",
    }
)
_BAD_CREDENTIALS = frozenset(
    {
        "ExpiredToken",
        "ExpiredTokenException",
        "InvalidAccessKeyId",
        "InvalidClientTokenId",
        "InvalidToken",
        "RequestExpired",
        "SignatureDoesNotMatch",
        "UnrecognizedClientException",
    }
)
_PUBLIC_GROUPS = (
    "http://acs.amazonaws.com/groups/global/AllUsers",
    "http://acs.amazonaws.com/groups/global/AuthenticatedUsers",
)


class AwsConnectionError(ScannerError):
    """AWS could not be reached or refused the credentials. Safe to show."""


class AwsAccessDenied(Exception):
    """The credentials work but may not make this call."""


@dataclass(frozen=True)
class Identity:
    account: str
    arn: str


@dataclass(frozen=True)
class AccessKey:
    user: str
    key_id: str
    created: datetime
    last_used: datetime | None
    """None when the key was never used."""


@dataclass(frozen=True)
class SecretEntry:
    """A Secrets Manager secret's metadata; never its value."""

    name: str
    arn: str
    last_changed: datetime | None
    description: str = ""
    tags: Mapping[str, str] = field(default_factory=dict)
    managed: bool = False
    """Owned and rotated by another AWS service, such as RDS."""


@dataclass(frozen=True)
class StoredObject:
    key: str
    size: int
    storage_class: str = "STANDARD"


class AwsReader(Protocol):
    def identity(self) -> Identity: ...

    def regions(self) -> tuple[str, ...]: ...

    def access_keys(self) -> Iterator[AccessKey]:
        """Active access keys of every IAM user."""
        ...

    def root_has_access_keys(self) -> bool: ...

    def secrets(self, region: str) -> Iterator[SecretEntry]: ...

    def secret_value(self, region: str, arn: str) -> str | None:
        """The current value, or None for a binary secret."""
        ...

    def buckets(self) -> list[str]: ...

    def is_public(self, bucket: str) -> bool: ...

    def objects(self, bucket: str) -> Iterator[StoredObject]: ...

    def object_bytes(self, bucket: str, key: str) -> bytes: ...


@contextmanager
def _aws_errors() -> Iterator[None]:
    """Turn boto3's errors into ours. Messages carry codes only, never request details."""
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        yield
    except ClientError as exc:
        code = _code(exc)
        if code in _DENIED:
            raise AwsAccessDenied(code) from None
        if code in _BAD_CREDENTIALS:
            raise AwsConnectionError(f"AWS refused the credentials ({code})") from None
        raise AwsConnectionError(f"AWS answered with an error ({code})") from None
    except BotoCoreError as exc:
        # NoCredentialsError, ProfileNotFound, EndpointConnectionError, expired logins...
        raise AwsConnectionError(f"could not use AWS ({type(exc).__name__})") from None


def _code(exc: Any) -> str:
    return str(exc.response.get("Error", {}).get("Code", "Unknown"))[:64]


class BotoAwsReader:
    """``AwsReader`` backed by boto3."""

    def __init__(self, location: AwsLocation) -> None:
        # Imported here: boto3 is only needed when an account is actually scanned.
        import boto3
        from botocore.config import Config

        with _aws_errors():
            self._session = boto3.Session(
                profile_name=None if location.profile == DEFAULT_PROFILE else location.profile
            )
        self._location = location
        self._config = Config(
            connect_timeout=settings.aws_timeout_seconds,
            read_timeout=settings.aws_timeout_seconds,
            retries={"mode": "standard", "max_attempts": 4},
        )
        self._clients: dict[tuple[str, str], Any] = {}
        self._identity: Identity | None = None

    def _client(self, service: str, region: str | None = None) -> Any:
        region = region or self._session.region_name or self._first_region()
        key = (service, region)
        if key not in self._clients:
            self._clients[key] = self._session.client(
                service, region_name=region, config=self._config
            )
        return self._clients[key]

    def _first_region(self) -> str:
        return self._location.regions[0] if self._location.regions else "us-east-1"

    def identity(self) -> Identity:
        if self._identity is None:
            with _aws_errors():
                answer = self._client("sts").get_caller_identity()
            self._identity = Identity(account=answer["Account"], arn=answer["Arn"])
        return self._identity

    def regions(self) -> tuple[str, ...]:
        if self._location.regions:
            return self._location.regions
        if self._session.region_name:
            return (self._session.region_name,)
        raise AwsConnectionError("the AWS profile has no region; list regions in the target")

    # IAM

    def access_keys(self) -> Iterator[AccessKey]:
        with _aws_errors():
            iam = self._client("iam")
            for page in iam.get_paginator("list_users").paginate():
                for user in page["Users"]:
                    yield from self._user_keys(iam, user["UserName"])

    @staticmethod
    def _user_keys(iam: Any, user: str) -> Iterator[AccessKey]:
        for page in iam.get_paginator("list_access_keys").paginate(UserName=user):
            for key in page["AccessKeyMetadata"]:
                if key["Status"] != "Active":
                    continue
                used = iam.get_access_key_last_used(AccessKeyId=key["AccessKeyId"])
                yield AccessKey(
                    user=user,
                    key_id=key["AccessKeyId"],
                    created=key["CreateDate"],
                    last_used=used.get("AccessKeyLastUsed", {}).get("LastUsedDate"),
                )

    def root_has_access_keys(self) -> bool:
        with _aws_errors():
            summary = self._client("iam").get_account_summary()["SummaryMap"]
        return int(summary.get("AccountAccessKeysPresent", 0)) > 0

    # Secrets Manager

    def secrets(self, region: str) -> Iterator[SecretEntry]:
        with _aws_errors():
            client = self._client("secretsmanager", region)
            for page in client.get_paginator("list_secrets").paginate():
                for item in page["SecretList"]:
                    dates = [
                        item[name]
                        for name in ("CreatedDate", "LastChangedDate", "LastRotatedDate")
                        if item.get(name) is not None
                    ]
                    yield SecretEntry(
                        name=item["Name"],
                        arn=item["ARN"],
                        last_changed=max(dates) if dates else None,
                        description=item.get("Description") or "",
                        tags={tag["Key"]: tag.get("Value", "") for tag in item.get("Tags") or []},
                        managed=bool(item.get("OwningService")),
                    )

    def secret_value(self, region: str, arn: str) -> str | None:
        with _aws_errors():
            answer = self._client("secretsmanager", region).get_secret_value(SecretId=arn)
        return answer.get("SecretString")

    # S3. Every call names the expected owner, so a target can only read its own account's
    # buckets, not a public bucket of someone else that happens to be listed in its URL.

    def buckets(self) -> list[str]:
        if self._location.buckets:
            return list(self._location.buckets)
        with _aws_errors():
            return [item["Name"] for item in self._client("s3").list_buckets()["Buckets"]]

    def is_public(self, bucket: str) -> bool:
        """Whether anyone can read the bucket through its policy or ACL.

        What the credentials may not read counts as not public.
        """
        s3 = self._client("s3")
        owner = {"Bucket": bucket, "ExpectedBucketOwner": self.identity().account}
        block = dict(self._account_block())
        for name, value in self._optional(
            s3.get_public_access_block, "PublicAccessBlockConfiguration", owner
        ).items():
            block[name] = bool(block.get(name)) or bool(value)
        if not block.get("RestrictPublicBuckets"):
            status = self._optional(s3.get_bucket_policy_status, "PolicyStatus", owner)
            if status.get("IsPublic"):
                return True
        if not block.get("IgnorePublicAcls"):
            acl = self._optional(s3.get_bucket_acl, None, owner)
            for grant in acl.get("Grants") or []:
                if grant.get("Grantee", {}).get("URI") in _PUBLIC_GROUPS:
                    return True
        return False

    def _account_block(self) -> Mapping[str, Any]:
        return self._optional(
            self._client("s3control").get_public_access_block,
            "PublicAccessBlockConfiguration",
            {"AccountId": self.identity().account},
        )

    @staticmethod
    def _optional(method: Any, key: str | None, arguments: dict[str, str]) -> Mapping[str, Any]:
        """A bucket setting, or {} when it is not set or may not be read."""
        from botocore.exceptions import ClientError

        with _aws_errors():
            try:
                answer = method(**arguments)
            except ClientError as exc:
                code = _code(exc)
                if code.startswith("NoSuch") and code != "NoSuchBucket":
                    return {}
                if code in _DENIED:
                    logger.info("Not allowed to read a bucket's public access settings")
                    return {}
                raise
        return answer if key is None else answer.get(key) or {}

    def objects(self, bucket: str) -> Iterator[StoredObject]:
        account = self.identity().account
        with _aws_errors():
            pages = self._client("s3").get_paginator("list_objects_v2")
            for page in pages.paginate(Bucket=bucket, ExpectedBucketOwner=account):
                for item in page.get("Contents") or []:
                    yield StoredObject(
                        key=item["Key"],
                        size=item["Size"],
                        storage_class=item.get("StorageClass", "STANDARD"),
                    )

    def object_bytes(self, bucket: str, key: str) -> bytes:
        limit = settings.aws_s3_max_object_kb * 1024
        with _aws_errors():
            answer = self._client("s3").get_object(
                Bucket=bucket, Key=key, ExpectedBucketOwner=self.identity().account
            )
            with answer["Body"] as body:
                return body.read(limit)
