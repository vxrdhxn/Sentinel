"""Which remote repository URLs Sentinel may clone (#101). No network access."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest
from pydantic import SecretStr

from backend.app.scans.remote import (
    RemoteCloneError,
    RemoteRepositoryPolicy,
    UnsafeRepositoryURLError,
    clone_command,
    parse_remote,
)

TOKEN = "ghp_" + "synthetic0token0for0tests0only0000"


def resolver_for(*addresses: str):  # type: ignore[no-untyped-def]
    def resolve(host, port, type=0):  # type: ignore[no-untyped-def]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in addresses]

    return resolve


def failing_resolver(host, port, type=0):  # type: ignore[no-untyped-def]
    raise socket.gaierror("no such host")


def policy(
    schemes: str = "https",
    hosts: str = "github.com,gitlab.com",
    private: bool = False,
    resolver=resolver_for("140.82.112.3"),  # type: ignore[no-untyped-def]
) -> RemoteRepositoryPolicy:
    return RemoteRepositoryPolicy(
        allowed_schemes=frozenset(schemes.split(",")),
        allowed_hosts=frozenset(hosts.split(",")),
        allow_private_hosts=private,
        resolver=resolver,
    )


@pytest.mark.parametrize(
    ("url", "scheme", "host", "port"),
    [
        ("https://github.com/org/repo.git", "https", "github.com", None),
        ("https://GitHub.com:8443/org/repo", "https", "github.com", 8443),
        ("git@github.com:org/repo.git", "ssh", "github.com", None),
        ("ssh://git@gitlab.com:2222/g/r.git", "ssh", "gitlab.com", 2222),
        ("http://[::1]:8080/r.git", "http", "::1", 8080),
    ],
)
def test_parse_remote(url: str, scheme: str, host: str, port: int | None) -> None:
    location = parse_remote(url)
    assert (location.scheme, location.host, location.port) == (scheme, host, port)


def test_public_https_repository_on_an_allowed_host_is_accepted() -> None:
    location = policy().check("https://github.com/org/repo.git")
    assert policy().resolve(location) == ["140.82.112.3"]


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("ssh://git@github.com/org/repo.git", "scheme 'ssh' is not allowed"),
        ("git@github.com:org/repo.git", "scheme 'ssh' is not allowed"),
        ("http://github.com/org/repo.git", "scheme 'http' is not allowed"),
        ("git://github.com/org/repo.git", "scheme 'git' is not allowed"),
        ("file:///srv/repos/x", "file URLs are not remote"),
        ("https://example.com/org/repo.git", "not in the allowed hosts"),
        ("https://127.0.0.1/org/repo.git", "local or private network address"),
        ("https://10.0.0.5/org/repo.git", "local or private network address"),
        ("https://192.168.1.10/org/repo.git", "local or private network address"),
        ("https://169.254.169.254/latest/meta-data", "local or private network address"),
        ("https://[::1]/org/repo.git", "local or private network address"),
        ("https://[fd00::1]/org/repo.git", "local or private network address"),
        ("https://0.0.0.0/org/repo.git", "local or private network address"),
        ("https://localhost/org/repo.git", "not a local network name"),
        ("https://git.corp.internal/org/repo.git", "not a local network name"),
        ("https://gitlab/org/repo.git", "not a local network name"),
        ("https://github.com:notaport/org/repo", "invalid port"),
    ],
)
def test_unsafe_urls_are_rejected_with_a_clear_message(url: str, message: str) -> None:
    with pytest.raises(UnsafeRepositoryURLError, match=message):
        policy().check(url)


def test_ssh_is_accepted_only_when_explicitly_allowed() -> None:
    assert policy(schemes="https,ssh").check("git@github.com:org/repo.git").scheme == "ssh"


def test_star_allows_any_public_host_but_not_private_ones() -> None:
    any_host = policy(hosts="*")
    assert any_host.check("https://git.example.com/org/repo.git")
    with pytest.raises(UnsafeRepositoryURLError):
        any_host.check("https://10.1.2.3/org/repo.git")


def test_private_hosts_can_be_allowed_for_internal_git_servers() -> None:
    internal = policy(schemes="http", hosts="127.0.0.1,gitlab", private=True)
    assert internal.check("http://127.0.0.1:8080/r.git")
    assert internal.check("http://gitlab/r.git")


@pytest.mark.parametrize(
    "addresses",
    [("10.0.0.7",), ("127.0.0.1",), ("140.82.112.3", "169.254.169.254")],
)
def test_host_resolving_to_a_private_address_is_rejected_at_clone_time(addresses) -> None:  # type: ignore[no-untyped-def]
    checker = policy(resolver=resolver_for(*addresses))
    location = checker.check("https://github.com/org/repo.git")
    with pytest.raises(UnsafeRepositoryURLError, match="resolves to a local or private"):
        checker.resolve(location)


def test_unresolvable_host_is_a_clone_error() -> None:
    checker = policy(resolver=failing_resolver)
    with pytest.raises(RemoteCloneError, match="could not be resolved"):
        checker.resolve(checker.check("https://github.com/org/repo.git"))


def test_from_settings_reads_comma_separated_lists(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from backend.app.config import Settings

    config = Settings(
        scan_remote_allowed_schemes=" HTTPS, ssh ",
        scan_remote_allowed_hosts="GitHub.com, git.example.com",
    )
    loaded = RemoteRepositoryPolicy.from_settings(config)
    assert loaded.allowed_schemes == {"https", "ssh"}
    assert loaded.allowed_hosts == {"github.com", "git.example.com"}
    assert loaded.allow_private_hosts is False


# --- The clone command --------------------------------------------------------------------


def command_for(url: str, **kwargs):  # type: ignore[no-untyped-def]
    options = {
        "branch": None,
        "all_branches": False,
        "token": SecretStr(TOKEN),
        "token_hosts": frozenset({"github.com"}),
    }
    options.update(kwargs)
    return clone_command("git", parse_remote(url), ["140.82.112.3"], Path("/tmp/x/repo"), **options)


def test_clone_is_hardened() -> None:
    command, env = command_for("https://github.com/org/repo.git")
    joined = " ".join(command)

    assert "protocol.allow=never" in joined
    assert "protocol.https.allow=always" in joined
    assert "http.followRedirects=false" in joined
    assert "http.curloptResolve=github.com:443:140.82.112.3" in joined
    assert "--no-checkout" in command and "--single-branch" in command
    assert command[-3:] == ["--", "https://github.com/org/repo.git", str(Path("/tmp/x/repo"))]
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_TERMINAL_PROMPT"] == "0"


def test_token_goes_into_the_environment_scoped_to_the_host() -> None:
    command, env = command_for("https://github.com/org/repo.git")

    assert TOKEN not in " ".join(command)
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
    assert env["GIT_CONFIG_VALUE_0"].startswith("Authorization: Basic ")


@pytest.mark.parametrize(
    "url",
    ["https://gitlab.com/org/repo.git", "http://github.com/org/repo.git"],
)
def test_token_is_not_sent_to_other_hosts_or_over_plain_http(url: str) -> None:
    command, env = command_for(url)
    assert "GIT_CONFIG_KEY_0" not in env
    assert TOKEN not in " ".join(command) + " ".join(env.values())


def test_scan_history_clones_all_branches_and_a_branch_can_be_chosen() -> None:
    command, _ = command_for("https://github.com/org/repo.git", all_branches=True, branch="dev")
    assert "--single-branch" not in command
    assert command[command.index("--branch") + 1] == "dev"
