"""CODEOWNERS parsing and matching (#131), following GitHub's documented examples."""

import subprocess
from pathlib import Path

import pytest

from backend.app.findings.codeowners import CodeOwners, format_owners, read_codeowners

GITHUB_EXAMPLE = """
# These owners will be the default owners for everything in the repo.
*       @global-owner1 @global-owner2

# Order is important; the last matching pattern takes the most precedence.
*.js    @js-owner #This is an inline comment.
*.go docs@example.com
*.txt @octo-org/octocats
/build/logs/ @doctocat
docs/*  docs@example.com
apps/ @octocat
/docs/ @doctocat
/scripts/ @doctocat @octocat
**/logs @octocat
/apps/ @octocat
/apps/github
"""


@pytest.mark.parametrize(
    ("path", "owners"),
    [
        ("README.md", ("@global-owner1", "@global-owner2")),
        ("src/app.js", ("@js-owner",)),
        ("main.go", ("docs@example.com",)),
        ("notes/todo.txt", ("@octo-org/octocats",)),
        # "/build/logs/" matches, but the later "**/logs" wins.
        ("build/logs/today.log", ("@octocat",)),
        ("docs/getting-started.md", ("@doctocat",)),
        ("scripts/deploy.sh", ("@doctocat", "@octocat")),
        ("deeply/nested/logs/app.log", ("@octocat",)),
        ("apps/web/index.html", ("@octocat",)),
        ("nested/apps/web/x.py", ("@octocat",)),
        # "/apps/github" has no owners: nobody owns it, even though "/apps/" matches.
        ("apps/github/workflow.yml", ()),
    ],
)
def test_github_documented_example(path: str, owners: tuple[str, ...]) -> None:
    assert CodeOwners.parse(GITHUB_EXAMPLE).owners_for(path) == owners


def test_star_slash_matches_direct_children_only() -> None:
    codeowners = CodeOwners.parse("* @default\ndocs/* @docs-team\n")

    assert codeowners.owners_for("docs/guide.md") == ("@docs-team",)
    assert codeowners.owners_for("docs/build/notes.md") == ("@default",)


def test_unanchored_name_matches_at_any_depth() -> None:
    codeowners = CodeOwners.parse("config @config-team\n")

    assert codeowners.owners_for("config/settings.py") == ("@config-team",)
    assert codeowners.owners_for("service/config/settings.py") == ("@config-team",)
    assert codeowners.owners_for("configuration.py") == ()


def test_anchored_path_matches_only_from_the_root() -> None:
    codeowners = CodeOwners.parse("/infra/terraform @platform\n")

    assert codeowners.owners_for("infra/terraform/main.tf") == ("@platform",)
    assert codeowners.owners_for("old/infra/terraform/main.tf") == ()


def test_invalid_lines_are_skipped() -> None:
    codeowners = CodeOwners.parse(
        "!negated @someone\n[abc] @someone\n*.py not-an-owner\n*.py @py-team\n"
    )

    assert [rule.pattern for rule in codeowners.rules] == ["*.py"]
    assert codeowners.owners_for("a.py") == ("@py-team",)


def test_escaped_hash_is_part_of_the_pattern() -> None:
    codeowners = CodeOwners.parse(r"\#notes.md @notes  # comment")

    assert codeowners.owners_for("#notes.md") == ("@notes",)


def test_format_owners_fits_the_column() -> None:
    assert format_owners(("@a", "@bb", "@ccc"), 7) == "@a @bb"
    assert format_owners(("@a",), 100) == "@a"
    assert format_owners((), 100) is None


def git(repository: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repository), *args], check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    return tmp_path


def commit(repository: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(repository, "add", "-A")
    git(repository, "commit", "-q", "-m", "files")


def test_reads_codeowners_from_head_in_github_order(repository: Path) -> None:
    commit(
        repository,
        {".github/CODEOWNERS": "* @from-github-dir\n", "CODEOWNERS": "* @from-root\n"},
    )

    codeowners = read_codeowners(repository)

    assert codeowners is not None
    assert codeowners.owners_for("x") == ("@from-github-dir",)


def test_reads_committed_content_not_the_working_tree(repository: Path) -> None:
    commit(repository, {"CODEOWNERS": "* @committed\n"})
    (repository / "CODEOWNERS").write_text("* @uncommitted\n")

    codeowners = read_codeowners(repository)

    assert codeowners is not None
    assert codeowners.owners_for("x") == ("@committed",)


def test_repository_without_codeowners(repository: Path) -> None:
    commit(repository, {"README.md": "hello\n"})

    assert read_codeowners(repository) is None


def test_empty_repository_and_missing_git(repository: Path, tmp_path: Path) -> None:
    assert read_codeowners(repository) is None
    assert read_codeowners(tmp_path / "not-a-repo") is None


def test_oversized_codeowners_is_ignored(repository: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    commit(repository, {"CODEOWNERS": "* @owner\n" * 10})
    monkeypatch.setattr("backend.app.findings.codeowners.MAX_CODEOWNERS_BYTES", 20)

    assert read_codeowners(repository) is None
