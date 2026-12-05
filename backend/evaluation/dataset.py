"""The labeled evaluation set: manifest schema, synthetic value generation, materialization.

The committed corpus contains no credential-shaped values. Templates mark where one goes
with ``{{gen:<generator>}}``. Rendering replaces each marker with a value generated from a
seed derived from (repository, path, marker index, generator), so every run produces the
same bytes and the values are random-looking but synthetic: none grants access to anything.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import string
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.findings.models import SecretType

DEFAULT_DATASET_DIR = Path(__file__).resolve().parents[2] / "evaluation"
MANIFEST_NAME = "ground_truth.json"
CORPUS_DIR_NAME = "corpus"

PLACEHOLDER = re.compile(r"\{\{gen:([a-z0-9_]+)\}\}")


class DatasetError(Exception):
    """The evaluation set is malformed. The message names the problem."""


class Label(StrEnum):
    SECRET = "secret"
    DECOY = "decoy"


SECRET_CATEGORIES = frozenset(
    {"hardcoded", "dotenv", "key_file", "connection_string", "history_only", "test_directory"}
)
DECOY_CATEGORIES = frozenset(
    {
        "placeholder",
        "documented_example",
        "test_dummy",
        "env_reference",
        "low_entropy_filler",
        "high_entropy_non_secret",
        "public_key",
    }
)


# --- Manifest ----------------------------------------------------------------------------


def _check_repo_path(path: str) -> str:
    pure = PurePosixPath(path)
    if pure.is_absolute() or ".." in pure.parts or "\\" in path or not path.strip():
        raise ValueError(f"invalid repository path: {path!r}")
    if pure.parts[0] == ".git":
        raise ValueError(f"path inside .git is not allowed: {path!r}")
    return path


class Commit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message: str = Field(min_length=1)
    files: dict[str, str] = Field(
        default_factory=dict,
        description="Path in the repository -> template path relative to corpus/",
    )
    delete: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_paths(self) -> Commit:
        for path in [*self.files, *self.files.values(), *self.delete]:
            _check_repo_path(path)
        return self


class Repository(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = ""
    commits: list[Commit] = Field(min_length=1)


class GroundTruthEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    repository: str
    file: str
    line: int = Field(ge=1)
    label: Label
    secret_type: SecretType | None
    category: str
    note: str = ""

    @model_validator(mode="after")
    def _check_label(self) -> GroundTruthEntry:
        if self.label is Label.SECRET:
            if self.secret_type is None:
                raise ValueError(f"{self.id}: a secret needs a secret_type")
            if self.category not in SECRET_CATEGORIES:
                raise ValueError(f"{self.id}: unknown secret category {self.category!r}")
        elif self.category not in DECOY_CATEGORIES:
            raise ValueError(f"{self.id}: unknown decoy category {self.category!r}")
        return self

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.repository, self.file, self.line)


class Manifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Literal[1]
    repositories: list[Repository] = Field(min_length=1)
    entries: list[GroundTruthEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_references(self) -> Manifest:
        names = [repo.name for repo in self.repositories]
        if len(names) != len(set(names)):
            raise ValueError("repository names must be unique")
        ids = [entry.id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("entry ids must be unique")
        keys = [entry.key for entry in self.entries]
        if len(keys) != len(set(keys)):
            raise ValueError("at most one entry per repository, file and line")
        unknown = {entry.repository for entry in self.entries} - set(names)
        if unknown:
            raise ValueError(f"entries reference unknown repositories: {sorted(unknown)}")
        return self


# --- Synthetic value generators ----------------------------------------------------------

_BASE32 = string.ascii_uppercase + "234567"
_ALNUM = string.ascii_letters + string.digits
_BASE64 = _ALNUM + "+/"
_HEX = "0123456789abcdef"


def _pick(rng: random.Random, alphabet: str, length: int) -> str:
    return "".join(rng.choice(alphabet) for _ in range(length))


def _pem_body(rng: random.Random, prefix: str, lines: int) -> str:
    body = prefix + _pick(rng, _BASE64, 64 * lines - len(prefix) - 20)
    return "\n".join(body[i : i + 64] for i in range(0, len(body), 64))


def _rsa_private_key(rng: random.Random) -> str:
    body = _pem_body(rng, "MIIEowIBAAKCAQEA", 25)
    return f"-----BEGIN RSA PRIVATE KEY-----\n{body}\n-----END RSA PRIVATE KEY-----"


def _openssh_private_key(rng: random.Random) -> str:
    body = _pem_body(rng, "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ", 6)
    return f"-----BEGIN OPENSSH PRIVATE KEY-----\n{body}\n-----END OPENSSH PRIVATE KEY-----"


def _slack_webhook_url(rng: random.Random) -> str:
    team = _pick(rng, string.ascii_uppercase + string.digits, 8)
    hook = _pick(rng, string.ascii_uppercase + string.digits, 10)
    return f"https://hooks.slack.com/services/T{team}/B{hook}/{_pick(rng, _ALNUM, 24)}"


GENERATORS: dict[str, Callable[[random.Random], str]] = {
    "aws_access_key_id": lambda rng: "AKIA" + _pick(rng, _BASE32, 16),
    "aws_secret_access_key": lambda rng: _pick(rng, _BASE64, 40),
    "github_pat": lambda rng: "ghp_" + _pick(rng, _ALNUM, 36),
    "github_fine_grained_pat": lambda rng: "github_pat_" + _pick(rng, _ALNUM + "_", 82),
    "slack_bot_token": lambda rng: (
        f"xoxb-{_pick(rng, string.digits, 12)}-{_pick(rng, string.digits, 13)}"
        f"-{_pick(rng, _ALNUM, 24)}"
    ),
    "slack_user_token": lambda rng: (
        f"xoxp-{_pick(rng, string.digits, 12)}-{_pick(rng, string.digits, 12)}"
        f"-{_pick(rng, string.digits, 13)}-{_pick(rng, _HEX, 32)}"
    ),
    "slack_webhook_url": _slack_webhook_url,
    "rsa_private_key": _rsa_private_key,
    "openssh_private_key": _openssh_private_key,
    "ssh_public_key": lambda rng: "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI" + _pick(rng, _BASE64, 43),
    "password": lambda rng: _pick(rng, _ALNUM, 18),
    "password_symbols": lambda rng: _pick(rng, _ALNUM + "!#%&*+?^~", 16),
    "hex32": lambda rng: _pick(rng, _HEX, 32),
    "hex40": lambda rng: _pick(rng, _HEX, 40),
    "hex64": lambda rng: _pick(rng, _HEX, 64),
    "uuid": lambda rng: str(uuid.UUID(int=rng.getrandbits(128), version=4)),
    "base64_22": lambda rng: _pick(rng, _BASE64, 22),
    "base64_43": lambda rng: _pick(rng, _BASE64, 43),
    "base64_88": lambda rng: _pick(rng, _BASE64, 86) + "==",
}


def _seed(repository: str, path: str, index: int, generator: str) -> int:
    material = "\0".join((repository, path, str(index), generator)).encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


@dataclass(frozen=True)
class GeneratedValue:
    generator: str
    line: int
    value: str


@dataclass(frozen=True)
class RenderedFile:
    text: str
    generated: tuple[GeneratedValue, ...]

    @property
    def lines(self) -> list[str]:
        return self.text.split("\n")


def render_template(template: str, *, repository: str, path: str) -> RenderedFile:
    """Replace every ``{{gen:name}}`` marker with its deterministic synthetic value."""
    parts: list[str] = []
    generated: list[GeneratedValue] = []
    line = 1
    last = 0
    for index, match in enumerate(PLACEHOLDER.finditer(template)):
        name = match.group(1)
        generator = GENERATORS.get(name)
        if generator is None:
            raise DatasetError(f"{repository}/{path}: unknown generator {name!r}")
        before = template[last : match.start()]
        parts.append(before)
        line += before.count("\n")
        value = generator(random.Random(_seed(repository, path, index, name)))
        parts.append(value)
        generated.append(GeneratedValue(generator=name, line=line, value=value))
        line += value.count("\n")
        last = match.end()
    parts.append(template[last:])
    return RenderedFile(text="".join(parts), generated=tuple(generated))


def _read_text(path: Path) -> str:
    # Normalize line endings so a Windows checkout renders the same bytes as Linux.
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


# --- Evaluation set ----------------------------------------------------------------------


class EvaluationSet:
    """A manifest and its corpus of templates, loaded from a directory."""

    def __init__(self, root: Path = DEFAULT_DATASET_DIR) -> None:
        self.root = Path(root)
        self.corpus = self.root / CORPUS_DIR_NAME
        manifest_path = self.root / MANIFEST_NAME
        try:
            self._manifest_text = _read_text(manifest_path)
        except OSError as exc:
            raise DatasetError(f"cannot read {manifest_path}: {exc.strerror}") from None
        try:
            self.manifest = Manifest.model_validate(json.loads(self._manifest_text))
        except ValueError as exc:  # JSONDecodeError and ValidationError are ValueErrors
            raise DatasetError(f"invalid {MANIFEST_NAME}: {exc}") from None

    @property
    def repositories(self) -> list[Repository]:
        return self.manifest.repositories

    @property
    def entries(self) -> list[GroundTruthEntry]:
        return self.manifest.entries

    def template_paths(self) -> list[str]:
        return sorted(
            {
                template
                for repo in self.repositories
                for commit in repo.commits
                for template in commit.files.values()
            }
        )

    def read_template(self, template: str) -> str:
        path = (self.corpus / template).resolve()
        if not path.is_relative_to(self.corpus.resolve()):
            raise DatasetError(f"template outside the corpus: {template}")
        try:
            return _read_text(path)
        except OSError:
            raise DatasetError(f"missing template: {template}") from None

    def render(self, repository: Repository) -> dict[str, RenderedFile]:
        """Every file the repository's commits write, rendered, keyed by repository path."""
        rendered: dict[str, RenderedFile] = {}
        for commit in repository.commits:
            for path, template in commit.files.items():
                if path in rendered:
                    # Line numbers in the ground truth would be ambiguous across versions.
                    raise DatasetError(f"{repository.name}/{path}: written by more than one commit")
                rendered[path] = render_template(
                    self.read_template(template), repository=repository.name, path=path
                )
        return rendered

    def validate(self) -> list[str]:
        """Check that the ground truth and the corpus agree. Returns the problems found."""
        problems: list[str] = []
        entries_by_file: dict[tuple[str, str], dict[int, GroundTruthEntry]] = {}
        for entry in self.entries:
            entries_by_file.setdefault((entry.repository, entry.file), {})[entry.line] = entry

        for repo in self.repositories:
            try:
                files = self.render(repo)
            except DatasetError as exc:
                problems.append(str(exc))
                continue

            present: set[str] = set()
            for commit in repo.commits:
                present.update(commit.files)
                for path in commit.delete:
                    if path not in present:
                        problems.append(f"{repo.name}: deletes {path}, which does not exist")
                    present.discard(path)

            for (repo_name, path), by_line in entries_by_file.items():
                if repo_name != repo.name:
                    continue
                if path not in files:
                    problems.append(f"{repo.name}/{path}: labeled, but no commit writes it")
                    continue
                lines = files[path].lines
                for line, entry in by_line.items():
                    if line > len(lines) or not lines[line - 1].strip():
                        problems.append(f"{entry.id}: {path}:{line} is missing or blank")

            for path, rendered in files.items():
                labeled = entries_by_file.get((repo.name, path), {})
                for value in rendered.generated:
                    if value.line not in labeled:
                        problems.append(
                            f"{repo.name}/{path}:{value.line}: generated "
                            f"{value.generator} value has no ground-truth entry"
                        )
        return problems

    def generated_values(self) -> list[str]:
        """Every synthetic value the corpus renders to. For leak checks in tests."""
        return [
            value.value
            for repo in self.repositories
            for rendered in self.render(repo).values()
            for value in rendered.generated
        ]

    def digest(self) -> str:
        """SHA-256 over the manifest and every template, identifying the exact inputs."""
        sha = hashlib.sha256()
        sha.update(MANIFEST_NAME.encode() + b"\0" + self._manifest_text.encode() + b"\0")
        for template in self.template_paths():
            sha.update(template.encode() + b"\0" + self.read_template(template).encode() + b"\0")
        return sha.hexdigest()

    def materialize(self, repository: Repository, destination: Path) -> Path:
        """Create the repository as a Git repository under ``destination``."""
        rendered = self.render(repository)
        repo_dir = destination / repository.name
        repo_dir.mkdir(parents=True)
        _git(repo_dir, "init", "-q")
        for number, commit in enumerate(repository.commits):
            for path in commit.files:
                target = repo_dir / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("w", encoding="utf-8", newline="\n") as handle:
                    handle.write(rendered[path].text)
            for path in commit.delete:
                (repo_dir / path).unlink()
            _git(repo_dir, "add", "-A")
            # Fixed identity and dates so the commit hashes are the same on every run.
            date = f"2026-01-01T00:{number:02d}:00+00:00"
            _git(
                repo_dir,
                "commit",
                "-q",
                "--no-verify",
                "-m",
                commit.message,
                env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
            )
        return repo_dir


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> None:
    command = [
        "git",
        "-c",
        "init.defaultBranch=main",
        "-c",
        "core.autocrlf=false",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "user.name=Sentinel Evaluation",
        "-c",
        "user.email=evaluation@sentinel.invalid",
        *args,
    ]
    try:
        subprocess.run(
            command,
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {})},
        )
    except FileNotFoundError:
        raise DatasetError("git executable not found") from None
    except subprocess.CalledProcessError as exc:
        raise DatasetError(f"git {args[0]} failed: {exc.stderr.strip()}") from None
