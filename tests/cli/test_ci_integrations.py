"""The CI/CD integrations (#154) stay in step with the command-line client they wrap."""

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
INTEGRATIONS = ROOT / "integrations"
ACTION = INTEGRATIONS / "github-action" / "action.yml"
GITLAB = INTEGRATIONS / "gitlab-ci" / "sentinel.gitlab-ci.yml"
JENKINS = INTEGRATIONS / "jenkins" / "Jenkinsfile"


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_action_points_at_the_bundled_cli() -> None:
    steps = load(ACTION)["runs"]["steps"]
    scan = next(step for step in steps if step.get("id") == "scan")
    cli = scan["env"]["SENTINEL_CLI"].replace("${{ github.action_path }}", str(ACTION.parent))
    assert Path(cli).resolve() == ROOT / "cli" / "sentinel.py"


def test_action_inputs_reach_the_script_only_through_the_environment() -> None:
    action = load(ACTION)
    scan = next(step for step in action["runs"]["steps"] if step.get("id") == "scan")
    # Expressions inside `run` would be pasted into the script before the shell sees it.
    assert "${{" not in scan["run"]
    env = scan["env"]
    for name in action["inputs"]:
        assert any(f"inputs.{name} }}}}" in value for value in env.values()), name


def test_action_masks_the_token_and_propagates_the_exit_code() -> None:
    scan = next(step for step in load(ACTION)["runs"]["steps"] if step.get("id") == "scan")
    assert "::add-mask::${SENTINEL_TOKEN}" in scan["run"]
    assert 'exit "$code"' in scan["run"]
    assert "--token" not in scan["run"]


def test_action_fail_on_default_matches_the_cli() -> None:
    from tests.cli.test_sentinel_cli import cli

    parser = cli.build_parser()
    scan_parser = parser._subparsers._group_actions[0].choices["scan"]  # noqa: SLF001
    defaults = {action.dest: action.default for action in scan_parser._actions}  # noqa: SLF001
    inputs = load(ACTION)["inputs"]
    assert inputs["fail-on"]["default"] == defaults["fail_on"]
    assert int(inputs["timeout"]["default"]) == defaults["timeout"]


def test_gitlab_template_is_a_hidden_job_using_masked_variables() -> None:
    template = load(GITLAB)
    job = template[".sentinel-scan"]
    script = "\n".join(job["script"])
    assert "sentinel.py scan" in script
    # The token comes from a CI/CD variable, never from the template itself.
    assert "SENTINEL_TOKEN" not in job["variables"]
    assert "--token" not in script


def test_jenkinsfile_uses_a_secret_credential_without_groovy_interpolation() -> None:
    text = JENKINS.read_text(encoding="utf-8")
    assert "withCredentials([string(credentialsId:" in text
    assert "variable: 'SENTINEL_TOKEN'" in text
    # Triple single quotes: the shell, not Groovy, expands the token.
    assert re.search(r"sh '''.*sentinel\.py scan", text, re.DOTALL)
    assert 'sh """' not in text
    assert "--token" not in text
