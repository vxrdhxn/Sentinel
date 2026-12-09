"""Context analysis: what a finding's location says about it.

A detection alone says "this looks like a secret". Context says where it lives and how
it got there, which changes what it means:

- the kind of file (``FileContext``): a key in a Terraform module or a CI workflow can
  reach infrastructure, one in a test fixture usually cannot;
- the commit that introduced it, its author and date (from Gitleaks), so a reviewer knows
  who to ask and how long it has been exposed;
- whether it is still in the current tree or only in history (``in_current_tree``);
- a keyed fingerprint of the value, so the same credential found in several files or
  repositories can be linked without ever storing it.

The analysis is deterministic and works on paths and metadata only. The secret value is
read once, in memory, to compute its fingerprint.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from enum import StrEnum

from backend.app.config import settings


class FileContext(StrEnum):
    """What kind of file a finding is in. Checked in this order; the first match wins."""

    TEST = "test"
    EXAMPLE = "example"
    DOCUMENTATION = "documentation"
    CI = "ci"
    INFRASTRUCTURE = "infrastructure"
    DEPLOYMENT = "deployment"
    CONFIGURATION = "configuration"
    SOURCE = "source"
    UNKNOWN = "unknown"


# Files whose secrets can reach infrastructure, pipelines or running services. A finding
# in one of these is scored as touching a high-impact resource.
HIGH_IMPACT_CONTEXTS = frozenset(
    {FileContext.CI, FileContext.INFRASTRUCTURE, FileContext.DEPLOYMENT}
)

_RULES: tuple[tuple[FileContext, re.Pattern[str]], ...] = (
    (
        FileContext.TEST,
        re.compile(
            r"(^|/)(tests?|specs?|__tests__|testdata|fixtures?|mocks?|e2e)(/|$)"
            r"|(^|/)test_[^/]*$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$|(^|/)conftest\.py$",
        ),
    ),
    (
        FileContext.EXAMPLE,
        re.compile(
            r"(^|/)(examples?|samples?|demos?)(/|$)|\.(example|sample|template|dist)$"
            r"|(^|/)[^/]*\.(example|sample)\.[a-z]+$",
        ),
    ),
    (
        FileContext.DOCUMENTATION,
        re.compile(r"(^|/)docs?(/|$)|\.(md|rst|adoc|txt)$|(^|/)readme[^/]*$"),
    ),
    (
        FileContext.CI,
        re.compile(
            r"(^|/)\.github/workflows/|(^|/)\.gitlab-ci\.ya?ml$|(^|/)jenkinsfile$"
            r"|(^|/)\.circleci/|(^|/)bitbucket-pipelines\.yml$|(^|/)azure-pipelines\.ya?ml$"
            r"|(^|/)\.travis\.yml$|(^|/)\.buildkite/|(^|/)\.drone\.ya?ml$",
        ),
    ),
    (
        FileContext.INFRASTRUCTURE,
        re.compile(
            r"\.(tf|tfvars|hcl)$|(^|/)terraform(/|$)|(^|/)(pulumi|cdk|cloudformation)(/|$)"
            r"|(^|/)ansible(/|$)|(^|/)(playbooks?|inventory)(/|$)",
        ),
    ),
    (
        FileContext.DEPLOYMENT,
        re.compile(
            r"(^|/)(k8s|kubernetes|helm|charts?|manifests?|deploy(ment)?s?|kustomize)(/|$)"
            r"|(^|/)(docker-)?compose[^/]*\.ya?ml$|(^|/)dockerfile[^/]*$|(^|/)values[^/]*\.ya?ml$"
            r"|(^|/)kustomization\.ya?ml$|(^|/)procfile$",
        ),
    ),
    (
        FileContext.CONFIGURATION,
        re.compile(
            r"(^|/)\.env([.-][^/]*)?$|\.(ini|cfg|conf|config|properties|toml|ya?ml|json|xml)$"
            r"|(^|/)(config|configs|settings|conf)(/|$)|(^|/)settings[^/]*\.py$"
            r"|(^|/)\.(npmrc|pypirc|netrc|dockercfg)$|(^|/)\.docker/config\.json$",
        ),
    ),
    (
        FileContext.SOURCE,
        re.compile(
            r"\.(py|js|jsx|ts|tsx|go|java|kt|rb|php|cs|c|cc|cpp|h|rs|swift|scala|sh|bash"
            r"|ps1|sql|r|m|pl|lua|dart|ex|exs|clj|groovy|vue|svelte)$",
        ),
    ),
)


def classify_path(path: str | None) -> FileContext:
    """The ``FileContext`` of a repository-relative path."""
    if not path:
        return FileContext.UNKNOWN
    normalized = path.replace("\\", "/").lower()
    for context, pattern in _RULES:
        if pattern.search(normalized):
            return context
    return FileContext.UNKNOWN


def is_high_impact(context: FileContext) -> bool:
    return context in HIGH_IMPACT_CONTEXTS


def _fingerprint_key() -> bytes:
    key = settings.secret_fingerprint_key or settings.jwt_secret_key
    return key.get_secret_value().encode("utf-8")


def value_fingerprint(secret: str | None, key: bytes | None = None) -> str | None:
    """A keyed hash (HMAC-SHA256) of a secret value, or None without a value.

    Equal values get equal fingerprints, which links a credential's occurrences. The key
    keeps the fingerprint from being checked against guessed values by anyone who reads
    the database but not the server's configuration.
    """
    if not secret:
        return None
    digest = hmac.new(key or _fingerprint_key(), secret.encode("utf-8"), hashlib.sha256)
    return digest.hexdigest()
