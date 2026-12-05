from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from backend.evaluation.dataset import (
    GENERATORS,
    DatasetError,
    EvaluationSet,
    Label,
    render_template,
)

# Credential shapes that must not appear literally in the committed corpus. A match is
# allowed only when it is an obvious non-secret: an AWS "EXAMPLE" key or a run of one
# repeated filler character.
CREDENTIAL_SHAPES = [
    re.compile(r"(?:AKIA|ASIA)[A-Z2-7]{16}"),
    re.compile(r"ghp_[0-9A-Za-z]{36}"),
    re.compile(r"github_pat_\w{82}"),
    re.compile(r"xox[bpae]-[0-9]{10,}"),
    re.compile(r"hooks\.slack\.com/services/T"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/=]{40}"),
]


def _is_obvious_dummy(value: str) -> bool:
    tail = re.sub(r"^(AKIA|ASIA|ghp_|github_pat_)", "", value)
    return value.endswith("EXAMPLE") or len(set(tail)) <= 2


@pytest.fixture(scope="module")
def evaluation_set() -> EvaluationSet:
    return EvaluationSet()


def test_committed_evaluation_set_is_consistent(evaluation_set: EvaluationSet) -> None:
    assert evaluation_set.validate() == []


def test_evaluation_set_has_secrets_and_decoys_of_every_type(
    evaluation_set: EvaluationSet,
) -> None:
    secrets = {e.secret_type for e in evaluation_set.entries if e.label is Label.SECRET}
    decoys = {e.category for e in evaluation_set.entries if e.label is Label.DECOY}
    assert len(secrets) >= 5
    assert {"placeholder", "test_dummy", "high_entropy_non_secret"} <= decoys


def test_committed_templates_contain_no_credential_shaped_values(
    evaluation_set: EvaluationSet,
) -> None:
    for template in evaluation_set.template_paths():
        text = evaluation_set.read_template(template)
        for shape in CREDENTIAL_SHAPES:
            for match in shape.finditer(text):
                assert _is_obvious_dummy(match.group()), f"{template}: {match.group()[:12]}..."


def test_rendering_is_deterministic(evaluation_set: EvaluationSet) -> None:
    first = [evaluation_set.render(repo) for repo in evaluation_set.repositories]
    second = [EvaluationSet().render(repo) for repo in EvaluationSet().repositories]
    assert first == second
    assert evaluation_set.digest() == EvaluationSet().digest()


def test_every_generator_output_has_the_shape_gitleaks_expects() -> None:
    template = "\n".join(f"{name}={{{{gen:{name}}}}}" for name in sorted(GENERATORS))
    rendered = render_template(template, repository="r", path="p")
    values = {value.generator: value.value for value in rendered.generated}

    assert re.fullmatch(r"AKIA[A-Z2-7]{16}", values["aws_access_key_id"])
    assert re.fullmatch(r"ghp_[0-9A-Za-z]{36}", values["github_pat"])
    assert re.fullmatch(r"github_pat_\w{82}", values["github_fine_grained_pat"])
    assert re.fullmatch(r"xoxb-\d{12}-\d{13}-\w{24}", values["slack_bot_token"])
    assert values["rsa_private_key"].startswith("-----BEGIN RSA PRIVATE KEY-----\n")
    assert values["rsa_private_key"].endswith("\n-----END RSA PRIVATE KEY-----")


def test_generated_values_land_on_the_reported_lines() -> None:
    template = "a\n{{gen:rsa_private_key}}\nb = {{gen:hex40}}\n"
    rendered = render_template(template, repository="r", path="p")
    lines = rendered.lines

    key, digest = rendered.generated
    assert key.line == 2 and lines[1] == "-----BEGIN RSA PRIVATE KEY-----"
    assert lines[digest.line - 1] == f"b = {digest.value}"


def test_same_generator_differs_by_position() -> None:
    rendered = render_template("{{gen:hex64}} {{gen:hex64}}", repository="r", path="p")
    assert rendered.generated[0].value != rendered.generated[1].value
    other = render_template("{{gen:hex64}}", repository="r", path="q")
    assert other.generated[0].value != rendered.generated[0].value


def test_unknown_generator_is_rejected() -> None:
    with pytest.raises(DatasetError, match="unknown generator"):
        render_template("{{gen:nope}}", repository="r", path="p")


# --- Validation of a broken evaluation set ---------------------------------------------


def _write_set(root: Path, entries: list[dict], template: str) -> EvaluationSet:
    (root / "corpus" / "repo").mkdir(parents=True)
    (root / "corpus" / "repo" / "app.py.tmpl").write_text(template)
    manifest = {
        "version": 1,
        "repositories": [
            {
                "name": "repo",
                "commits": [{"message": "init", "files": {"app.py": "repo/app.py.tmpl"}}],
            }
        ],
        "entries": entries,
    }
    (root / "ground_truth.json").write_text(json.dumps(manifest))
    return EvaluationSet(root)


def _entry(line: int, **overrides: object) -> dict:
    return {
        "id": f"e{line}",
        "repository": "repo",
        "file": "app.py",
        "line": line,
        "label": "secret",
        "secret_type": "access_token",
        "category": "hardcoded",
        **overrides,
    }


def test_validation_reports_unlabeled_values_and_bad_lines(tmp_path: Path) -> None:
    evaluation_set = _write_set(
        tmp_path,
        [_entry(1), _entry(9)],
        "token = '{{gen:github_pat}}'\n\nother = '{{gen:hex40}}'\n",
    )

    problems = evaluation_set.validate()

    assert any("app.py:3: generated hex40 value has no ground-truth entry" in p for p in problems)
    assert any("e9: app.py:9 is missing or blank" in p for p in problems)
    assert len(problems) == 2


def test_manifest_rejects_a_secret_without_type(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="needs a secret_type"):
        _write_set(tmp_path, [_entry(1, secret_type=None)], "x\n")


def test_manifest_rejects_paths_outside_the_repository(tmp_path: Path) -> None:
    (tmp_path / "corpus").mkdir()
    manifest = {
        "version": 1,
        "repositories": [
            {"name": "repo", "commits": [{"message": "m", "files": {"../escape": "a.tmpl"}}]}
        ],
        "entries": [_entry(1)],
    }
    (tmp_path / "ground_truth.json").write_text(json.dumps(manifest))
    with pytest.raises(DatasetError, match="invalid repository path"):
        EvaluationSet(tmp_path)


# --- Materialization --------------------------------------------------------------------


def _git_output(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


def test_materialize_replays_history_with_fixed_hashes(
    evaluation_set: EvaluationSet, tmp_path: Path
) -> None:
    legacy = next(r for r in evaluation_set.repositories if r.name == "legacy-monolith")

    first = evaluation_set.materialize(legacy, tmp_path / "a")
    second = evaluation_set.materialize(legacy, tmp_path / "b")

    assert _git_output(first, "rev-list", "HEAD") == _git_output(second, "rev-list", "HEAD")
    assert len(_git_output(first, "rev-list", "HEAD").split()) == 2
    # Deleted at HEAD, still in history.
    assert not (first / "config" / "credentials.ini").exists()
    assert "config/credentials.ini" in _git_output(first, "log", "--name-only", "--format=")
    assert b"\r\n" not in (first / "config" / "credentials.ini.example").read_bytes()
