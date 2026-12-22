"""AWS scanning with a fake account and real Gitleaks."""

import json
import shutil
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest

from backend.app.analysis.context import value_fingerprint
from backend.app.aws.location import AwsLocation
from backend.app.aws.reader import (
    AccessKey,
    AwsAccessDenied,
    AwsConnectionError,
    Identity,
    SecretEntry,
    StoredObject,
)
from backend.app.aws.scanner import MAX_LOCATION, AwsScanner, is_scannable
from backend.app.config import settings
from backend.app.risk.models import ExposureLevel
from backend.app.scanners.models import RawSecretType, ScanInput

pytestmark = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks is not installed"
)

NOW = datetime(2026, 12, 22, tzinfo=UTC)
AWS_KEY = "AKIA" + "Z3MSJV4WWNKWW5FD"


def days_ago(days: int) -> datetime:
    return NOW - timedelta(days=days)


class FakeAccount:
    def __init__(self) -> None:
        self.keys: list[AccessKey] = []
        self.root_keys = False
        self.secret_list: list[SecretEntry] = []
        self.values: dict[str, str] = {}
        self.files: dict[str, dict[str, bytes]] = {}
        self.public: set[str] = set()
        self.denied: set[str] = set()
        self.identity_error: Exception | None = None

    def __call__(self, location: AwsLocation) -> "FakeAccount":
        return self

    def _allow(self, call: str) -> None:
        if call in self.denied:
            raise AwsAccessDenied(call)

    def identity(self) -> Identity:
        if self.identity_error is not None:
            raise self.identity_error
        return Identity("123456789012", "arn:aws:iam::123456789012:user/sentinel-scanner")

    def regions(self) -> tuple[str, ...]:
        return ("us-east-1",)

    def access_keys(self) -> Iterator[AccessKey]:
        self._allow("iam")
        yield from self.keys

    def root_has_access_keys(self) -> bool:
        self._allow("iam")
        return self.root_keys

    def secrets(self, region: str) -> Iterator[SecretEntry]:
        self._allow("secrets")
        yield from self.secret_list

    def secret_value(self, region: str, arn: str) -> str | None:
        self._allow("values")
        return self.values.get(arn)

    def buckets(self) -> list[str]:
        self._allow("s3")
        return list(self.files)

    def is_public(self, bucket: str) -> bool:
        return bucket in self.public

    def objects(self, bucket: str) -> Iterator[StoredObject]:
        self._allow(bucket)
        for key, data in self.files[bucket].items():
            yield StoredObject(key, len(data))

    def object_bytes(self, bucket: str, key: str) -> bytes:
        self._allow(f"{bucket}/{key}")
        return self.files[bucket][key]


@pytest.fixture
def account() -> FakeAccount:
    return FakeAccount()


def scan(account: FakeAccount) -> tuple[dict, AwsScanner]:
    scanner = AwsScanner(reader_factory=account, clock=lambda: NOW)
    results = scanner.scan(
        ScanInput(target_id="prod", content="", extra={"repository_url": "aws://default"})
    )
    return {item.location: item for item in results}, scanner


def secret(name: str, age: int, **extra: object) -> SecretEntry:
    return SecretEntry(name=name, arn=f"arn:{name}", last_changed=days_ago(age), **extra)  # type: ignore[arg-type]


def test_old_access_keys_are_reported_as_stale_or_unused(account: FakeAccount) -> None:
    account.keys = [
        AccessKey("ci", AWS_KEY, days_ago(200), days_ago(1)),
        AccessKey("bob", "AKIA" + "A" * 12 + "BBBB", days_ago(200), None),
        AccessKey("eve", "AKIA" + "A" * 12 + "CCCC", days_ago(200), days_ago(150)),
        AccessKey("new", "AKIA" + "A" * 12 + "DDDD", days_ago(5), None),
    ]

    found, scanner = scan(account)

    assert set(found) == {
        "aws-iam/user/ci/stale-access-key/W5FD",
        "aws-iam/user/bob/unused-access-key/BBBB",
        "aws-iam/user/eve/unused-access-key/CCCC",
    }
    stale = found["aws-iam/user/ci/stale-access-key/W5FD"]
    assert stale.secret_type is RawSecretType.AWS_KEY
    assert stale.committed_at == days_ago(200)
    # The same key leaked in Git has this fingerprint, which links the two.
    assert stale.value_fingerprint == value_fingerprint(AWS_KEY)
    assert AWS_KEY not in stale.model_dump_json()
    assert scanner.incomplete is False


def test_root_access_keys_are_reported(account: FakeAccount) -> None:
    account.root_keys = True

    found, _ = scan(account)

    assert found["aws-iam/root/access-key"].confidence == 1.0


def test_stale_secrets_are_reported_without_reading_values(account: FakeAccount) -> None:
    account.denied = {"values"}
    account.secret_list = [
        secret("prod/db", 120),
        secret("prod/new", 3),
        secret("rds!cluster", 400, managed=True),
    ]

    found, scanner = scan(account)

    assert set(found) == {"aws-secrets/us-east-1/prod/db"}
    assert found["aws-secrets/us-east-1/prod/db"].value_fingerprint is None
    assert scanner.incomplete is False


def test_secret_values_link_to_leaks_when_reading_is_on(
    account: FakeAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "aws_read_secret_values", True)
    account.secret_list = [secret("prod/db", 120), secret("prod/raw", 120)]
    account.values = {
        "arn:prod/db": json.dumps({"host": "db.internal", "password": "correct-horse"}),
        "arn:prod/raw": "raw-value",
    }

    found, _ = scan(account)

    assert set(found) == {
        "aws-secrets/us-east-1/prod/db/password",
        "aws-secrets/us-east-1/prod/raw",
    }
    db = found["aws-secrets/us-east-1/prod/db/password"]
    assert db.value_fingerprint == value_fingerprint("correct-horse")
    assert "correct-horse" not in db.model_dump_json()


def test_credentials_in_secret_descriptions_and_tags_are_found(account: FakeAccount) -> None:
    account.secret_list = [
        secret("app", 1, description=f"old key {AWS_KEY} remove later"),
        secret("web", 1, tags={"aws_key": AWS_KEY}),
    ]

    found, _ = scan(account)

    assert set(found) == {
        "aws-secrets/us-east-1/app/description:1",
        "aws-secrets/us-east-1/web/tags/aws_key:1",
    }


def test_credentials_in_s3_objects_are_found(account: FakeAccount) -> None:
    leak = f"region=eu\naws_key={AWS_KEY}\n".encode()
    account.files = {
        "app-config": {"prod/app.env": leak, "logo.png": leak, "dump.sql": b"\x00" + leak},
        "website": {"config.json": leak},
    }
    account.public = {"website"}

    found, scanner = scan(account)

    assert set(found) == {"s3/app-config/prod/app.env:2", "s3/website/config.json:2"}
    assert found["s3/app-config/prod/app.env:2"].exposure is None
    assert found["s3/website/config.json:2"].exposure is ExposureLevel.PUBLIC
    assert scanner.incomplete is False


def test_a_denied_service_is_skipped_and_marks_the_scan_incomplete(account: FakeAccount) -> None:
    account.denied = {"iam", "locked"}
    account.files = {"locked": {}, "open": {"a.env": f"aws_key={AWS_KEY}".encode()}}

    found, scanner = scan(account)

    assert set(found) == {"s3/open/a.env:1"}
    assert scanner.incomplete is True


def test_the_object_limit_marks_the_scan_incomplete(
    account: FakeAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "aws_s3_max_objects", 1)
    account.files = {"b": {"a.txt": b"hello", "b.env": f"aws_key={AWS_KEY}".encode()}}

    found, scanner = scan(account)

    assert found == {}
    assert scanner.incomplete is True


def test_a_scan_that_may_read_nothing_fails(account: FakeAccount) -> None:
    account.denied = {"iam", "secrets", "s3"}
    with pytest.raises(AwsConnectionError, match="may not read"):
        scan(account)


def test_bad_credentials_fail_the_scan(account: FakeAccount) -> None:
    account.identity_error = AwsConnectionError("AWS refused the credentials (ExpiredToken)")
    with pytest.raises(AwsConnectionError, match="ExpiredToken"):
        scan(account)


def test_very_long_object_keys_fit_the_database_and_stay_unique(account: FakeAccount) -> None:
    leak = f"aws_key={AWS_KEY}".encode()
    prefix = "x/" * 480
    account.files = {"b": {f"{prefix}1.env": leak, f"{prefix}2.env": leak}}

    found, _ = scan(account)

    assert len(found) == 2
    assert all(len(location) <= MAX_LOCATION + 10 for location in found)


@pytest.mark.parametrize(
    ("key", "size", "storage", "expected"),
    [
        (".env.production", 10, "STANDARD", True),
        ("terraform.tfstate", 10, "STANDARD", True),
        ("home/.aws/credentials", 10, "STANDARD", True),
        ("photo.jpg", 10, "STANDARD", False),
        ("empty.json", 0, "STANDARD", False),
        ("huge.json", 10**9, "STANDARD", False),
        ("archived.json", 10, "DEEP_ARCHIVE", False),
    ],
)
def test_only_readable_text_objects_are_downloaded(
    key: str, size: int, storage: str, expected: bool
) -> None:
    assert is_scannable(StoredObject(key, size, storage)) is expected
