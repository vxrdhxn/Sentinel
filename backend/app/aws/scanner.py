"""Secret scanning for AWS accounts.

An AWS target is scanned for three things:

- **IAM access keys** that should not be there: any access key of the root user, active
  keys older than ``AWS_ACCESS_KEY_MAX_AGE_DAYS`` (stale, not rotated) and, among those,
  keys not used for as long (unused, safe to delete). A key's ID is fingerprinted, which
  links it to the same key leaked in Git or in a cluster.
- **Secrets Manager** secrets not changed for ``AWS_SECRET_MAX_AGE_DAYS`` (not rotated),
  and credentials typed into a secret's description or tags, which anyone who may list
  secrets can read. Values are only read with ``AWS_READ_SECRET_VALUES``: then each stale
  value is fingerprinted, in memory, to link it to the same value leaked elsewhere.
- **S3 objects** that look like text (configuration, code, dumps, state files...), up to a
  size and a number per bucket. Findings in a bucket anyone can read are scored as public.

Text is scanned with Gitleaks (built-in and custom rules). Nothing in the account is ever
changed. When the credentials may not read a service, or a bucket has more objects than the
limit, the rest is still scanned and the scan is marked ``incomplete``, so findings missing
from it are not taken for fixed.

Finding locations read ``aws-iam/...``, ``aws-secrets/<region>/<name>`` and
``s3/<bucket>/<key>``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import UTC, datetime, timedelta

from backend.app.analysis.context import value_fingerprint
from backend.app.aws.location import AwsLocation, parse_aws_url
from backend.app.aws.reader import (
    AwsAccessDenied,
    AwsConnectionError,
    AwsReader,
    BotoAwsReader,
    SecretEntry,
    StoredObject,
)
from backend.app.config import settings
from backend.app.risk.models import ExposureLevel
from backend.app.rules.models import DetectionRule
from backend.app.scanners.models import RawSecretType, ScanInput, ScannerMetadata, ScanResult
from backend.app.scanners.texts import ScannedText, scan_texts

logger = logging.getLogger(__name__)

SCANNER_NAME = "aws"
ROOT_KEY_RULE = "aws-root-access-key"
STALE_KEY_RULE = "aws-iam-stale-access-key"
UNUSED_KEY_RULE = "aws-iam-unused-access-key"
STALE_SECRET_RULE = "aws-stale-secret"
# Stored correctly; the finding is about rotation, not exposure.
STALE_CONFIDENCE = 0.5
# findings.file_path holds 1000 characters, and an S3 key can have 1024.
MAX_LOCATION = 900

_TEXT_NAME = re.compile(
    r"(^|/)\.env[^/]*$|(^|/)(credentials|id_(rsa|dsa|ecdsa|ed25519)|dockerfile|jenkinsfile)$"
    r"|(^|/)\.(npmrc|pypirc|netrc|pgpass|git-credentials|htpasswd|bash_history)$"
    r"|\.(json|ya?ml|toml|ini|cfg|conf|config|properties|xml|txt|md|csv|log|sql|tf|tfvars|tfstate"
    r"|hcl|sh|bash|ps1|bat|py|ipynb|js|mjs|cjs|jsx|ts|tsx|go|java|kt|rb|php|cs|rs|html?|pem|key"
    r"|ppk|pgpass|bak|backup|old|orig|template|env)$",
    re.IGNORECASE,
)
# Reading these fails or costs a restore.
_ARCHIVED = frozenset({"GLACIER", "DEEP_ARCHIVE"})

ReaderFactory = Callable[[AwsLocation], AwsReader]


class AwsScanner:
    def __init__(
        self,
        reader_factory: ReaderFactory | None = None,
        custom_rules: Sequence[DetectionRule] = (),
        gitleaks_path: str | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._reader_factory = reader_factory or BotoAwsReader
        self._custom_rules = tuple(custom_rules)
        self._gitleaks_path = gitleaks_path
        self._clock = clock or (lambda: datetime.now(UTC))
        self._deadline = float("inf")
        self.incomplete = False
        """Whether the last scan could not read everything it covers."""

    def scan(self, scan_input: ScanInput) -> list[ScanResult]:
        self.incomplete = False
        self._deadline = time.monotonic() + settings.scan_timeout_seconds
        target = scan_input.target_id
        reader = self._reader_factory(
            parse_aws_url(str(scan_input.extra.get("repository_url", "")))
        )
        reader.identity()  # fails here, with a clear message, when the credentials do not work

        parts: list[tuple[str, Callable[[], list[ScanResult]]]] = [
            ("the root user", lambda: self._root(reader, target)),
            ("IAM users", lambda: self._access_keys(reader, target)),
        ]
        parts += [
            (
                f"Secrets Manager in {region}",
                lambda region=region: self._secrets(reader, target, region),
            )
            for region in reader.regions()
        ]
        parts.append(("S3", lambda: self._buckets(reader, target)))

        results: list[ScanResult] = []
        denied = 0
        for name, run in parts:
            try:
                results += run()
            except AwsAccessDenied:
                denied += 1
                self.incomplete = True
                logger.warning("Not allowed to read %s for target %s; skipping it", name, target)
        if denied == len(parts):
            raise AwsConnectionError("the AWS credentials may not read IAM, Secrets Manager or S3")
        return results

    def _check_deadline(self) -> None:
        if time.monotonic() > self._deadline:
            raise TimeoutError("scan timed out")

    # IAM

    def _root(self, reader: AwsReader, target: str) -> list[ScanResult]:
        if not reader.root_has_access_keys():
            return []
        return [
            _result(
                target, "aws-iam/root/access-key", RawSecretType.AWS_KEY, ROOT_KEY_RULE, 1.0, None
            )
        ]

    def _access_keys(self, reader: AwsReader, target: str) -> list[ScanResult]:
        oldest = self._clock() - timedelta(days=settings.aws_access_key_max_age_days)
        results = []
        for key in reader.access_keys():
            self._check_deadline()
            if key.created > oldest:
                continue
            unused = key.last_used is None or key.last_used <= oldest
            kind = "unused-access-key" if unused else "stale-access-key"
            results.append(
                _result(
                    target,
                    # The last characters identify the key: a user has at most two.
                    f"aws-iam/user/{key.user}/{kind}/{key.key_id[-4:]}",
                    RawSecretType.AWS_KEY,
                    UNUSED_KEY_RULE if unused else STALE_KEY_RULE,
                    STALE_CONFIDENCE,
                    key.key_id,
                    key.created,
                )
            )
        return results

    # Secrets Manager

    def _secrets(self, reader: AwsReader, target: str, region: str) -> list[ScanResult]:
        oldest = self._clock() - timedelta(days=settings.aws_secret_max_age_days)
        results: list[ScanResult] = []
        texts: list[ScannedText] = []
        for secret in reader.secrets(region):
            self._check_deadline()
            base = _shorten(f"aws-secrets/{region}/{secret.name}")
            if secret.description:
                texts.append(ScannedText(f"{base}/description", secret.description))
            texts += [
                ScannedText(f"{base}/tags/{name}", f"{name}={value}")
                for name, value in secret.tags.items()
            ]
            if secret.managed or secret.last_changed is None or secret.last_changed > oldest:
                continue
            for part, value in self._values(reader, region, secret).items():
                results.append(
                    _result(
                        target,
                        f"{base}/{part[:80]}" if part else base,
                        RawSecretType.UNKNOWN,
                        STALE_SECRET_RULE,
                        STALE_CONFIDENCE,
                        value,
                        secret.last_changed,
                    )
                )
        return results + self._gitleaks(texts, target)

    def _values(self, reader: AwsReader, region: str, secret: SecretEntry) -> dict[str, str | None]:
        """The secret's values by JSON key, or one unnamed entry when there are no keys."""
        if not settings.aws_read_secret_values:
            return {"": None}
        try:
            value = reader.secret_value(region, secret.arn)
        except AwsAccessDenied:
            logger.info("Not allowed to read a secret's value; reporting it without")
            return {"": None}
        try:
            fields = json.loads(value or "")
        except json.JSONDecodeError:
            return {"": value}
        if not isinstance(fields, dict):
            return {"": value}
        # Only the fields that hold a credential; host, port, engine and names do not.
        credentials = {
            str(name): item
            for name, item in fields.items()
            if isinstance(item, str) and _CREDENTIAL_FIELD.search(str(name))
        }
        return dict(credentials) or {"": value}

    # S3

    def _buckets(self, reader: AwsReader, target: str) -> list[ScanResult]:
        results: list[ScanResult] = []
        buckets = reader.buckets()
        denied = 0
        for bucket in buckets:
            self._check_deadline()
            try:
                found = self._gitleaks(self._object_texts(reader, bucket), target)
                if found and reader.is_public(bucket):
                    found = [
                        item.model_copy(update={"exposure": ExposureLevel.PUBLIC}) for item in found
                    ]
                results += found
            except AwsAccessDenied:
                denied += 1
                self.incomplete = True
                logger.warning("Not allowed to list a bucket for target %s; skipping it", target)
        if buckets and denied == len(buckets):
            raise AwsAccessDenied("no bucket may be read")
        return results

    def _object_texts(self, reader: AwsReader, bucket: str) -> Iterator[ScannedText]:
        read = 0
        for item in reader.objects(bucket):
            self._check_deadline()
            if not is_scannable(item):
                continue
            if read >= settings.aws_s3_max_objects:
                self.incomplete = True
                logger.warning(
                    "Bucket has more than %d objects to scan; the rest are skipped", read
                )
                return
            read += 1
            try:
                data = reader.object_bytes(bucket, item.key)
            except AwsAccessDenied:
                self.incomplete = True
                continue
            if b"\x00" in data:
                continue  # binary, whatever its name says
            yield ScannedText(
                _shorten(f"s3/{bucket}/{item.key}"), data.decode("utf-8", errors="replace")
            )

    def _gitleaks(self, texts: Iterable[ScannedText], target: str) -> list[ScanResult]:
        return scan_texts(
            texts,
            target_id=target,
            scanner_name=SCANNER_NAME,
            custom_rules=self._custom_rules,
            gitleaks_path=self._gitleaks_path,
        )


_CREDENTIAL_FIELD = re.compile(r"pass|pwd|secret|token|key|credential|private|auth", re.IGNORECASE)


def is_scannable(item: StoredObject) -> bool:
    """Whether an S3 object is worth downloading: a text file of a reasonable size."""
    return (
        0 < item.size <= settings.aws_s3_max_object_kb * 1024
        and item.storage_class not in _ARCHIVED
        and _TEXT_NAME.search(item.key) is not None
    )


def _shorten(location: str) -> str:
    """Cut a very long location, keeping it unique with a hash of the whole."""
    if len(location) <= MAX_LOCATION:
        return location
    digest = hashlib.sha256(location.encode("utf-8")).hexdigest()[:16]
    return f"{location[: MAX_LOCATION - 20]}...{digest}"


def _result(
    target: str,
    location: str,
    secret_type: RawSecretType,
    rule: str,
    confidence: float,
    value: str | None,
    since: datetime | None = None,
) -> ScanResult:
    return ScanResult(
        secret_type=secret_type,
        source=target,
        location=location,
        confidence=confidence,
        metadata=ScannerMetadata(scanner_name=SCANNER_NAME, detection_method=rule),
        present_in_current_tree=True,
        committed_at=since,
        value_fingerprint=value_fingerprint(value),
    )
