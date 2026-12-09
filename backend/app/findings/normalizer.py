from backend.app.analysis.context import classify_path
from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.scanners.models import RawSecretType, ScanResult


class FindingNormalizer:
    """Normalize scanner-specific results into Sentinel findings."""

    SECRET_TYPE_MAP = {
        RawSecretType.AWS_KEY: SecretType.CLOUD_CREDENTIAL,
        RawSecretType.GITHUB_TOKEN: SecretType.ACCESS_TOKEN,
        RawSecretType.SLACK_TOKEN: SecretType.AUTH_TOKEN,
        RawSecretType.PRIVATE_KEY: SecretType.PRIVATE_KEY,
        RawSecretType.GENERIC_PASSWORD: SecretType.GENERIC_CREDENTIAL,
        RawSecretType.UNKNOWN: SecretType.UNKNOWN,
    }

    def normalize(self, result: ScanResult) -> NormalizedFinding:
        return NormalizedFinding(
            secret_type=self.SECRET_TYPE_MAP[result.secret_type],
            source=result.source,
            location=result.location,
            confidence=result.confidence,
            metadata=result.metadata,
            present_in_current_tree=result.present_in_current_tree,
            liveness=result.liveness,
            file_context=classify_path(_path_of(result.location)),
            commit=result.commit,
            commit_author=result.commit_author,
            committed_at=result.committed_at,
            value_fingerprint=result.value_fingerprint,
        )


def _path_of(location: str) -> str:
    path, sep, line = location.rpartition(":")
    return path if sep and path and line.isdigit() else location
