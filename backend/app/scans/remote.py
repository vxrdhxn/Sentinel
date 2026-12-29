"""Remote Git repositories: URL policy and temporary clones (#101).

RepositoryTarget (remote URL) -> RemoteRepositoryPolicy.check -> RemoteRepositoryCloner.clone
-> temporary local clone -> GitScanner -> clone deleted

The policy decides which URLs Sentinel may fetch from: allowed schemes and hosts, and never
a local or private network address unless an operator allows it. The cloner fetches into a
per-scan temporary directory, enforces the scan timeout and a size limit, and always deletes
the directory, whether the scan succeeds or fails.

Messages of the errors raised here are safe to show to clients: they never contain the
token, git output or the temporary path.
"""

from __future__ import annotations

import base64
import ipaddress
import logging
import os
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr

from backend.app.config import Settings, settings
from backend.app.targets.models import _SCP_LIKE_PATTERN

logger = logging.getLogger(__name__)

DEFAULT_PORTS = {"https": 443, "http": 80, "git": 9418, "ssh": 22}
# Names that resolve to the local machine or an internal network.
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa")


class UnsafeRepositoryURLError(ValueError):
    """The URL is not allowed by the remote repository policy. Client-safe message."""


class RemoteCloneError(Exception):
    """A clone failed. Client-safe message."""


def _split_list(value: str) -> frozenset[str]:
    return frozenset(item.strip().lower() for item in value.split(",") if item.strip())


@dataclass(frozen=True)
class RemoteLocation:
    """The parts of a remote repository URL the policy and the cloner need."""

    url: str
    scheme: str
    host: str
    port: int | None

    @property
    def effective_port(self) -> int:
        return self.port or DEFAULT_PORTS[self.scheme]


def parse_remote(url: str) -> RemoteLocation:
    """Parse a remote URL or scp-like address (``git@host:org/repo``, which is SSH)."""
    if "://" in url:
        parts = urlsplit(url)
        try:
            port = parts.port
        except ValueError:
            raise UnsafeRepositoryURLError("repository URL has an invalid port") from None
        host = (parts.hostname or "").lower()
        if not host:
            raise UnsafeRepositoryURLError("repository URL must include a host")
        return RemoteLocation(url=url, scheme=parts.scheme.lower(), host=host, port=port)

    match = _SCP_LIKE_PATTERN.fullmatch(url)
    if match is None:
        raise UnsafeRepositoryURLError("repository location is not a remote Git URL")
    return RemoteLocation(url=url, scheme="ssh", host=match.group("host").lower(), port=None)


def _ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


Resolver = Callable[..., list]


class RemoteRepositoryPolicy:
    """Which remote repositories Sentinel may clone."""

    def __init__(
        self,
        *,
        allowed_schemes: frozenset[str],
        allowed_hosts: frozenset[str],
        allow_private_hosts: bool = False,
        resolver: Resolver = socket.getaddrinfo,
    ) -> None:
        self.allowed_schemes = allowed_schemes
        # "*" allows any host; the private-address checks still apply.
        self.allowed_hosts = None if "*" in allowed_hosts else allowed_hosts
        self.allow_private_hosts = allow_private_hosts
        self._resolver = resolver

    @classmethod
    def from_settings(cls, config: Settings = settings) -> RemoteRepositoryPolicy:
        return cls(
            allowed_schemes=_split_list(config.scan_remote_allowed_schemes),
            allowed_hosts=_split_list(config.scan_remote_allowed_hosts),
            allow_private_hosts=config.scan_remote_allow_private_hosts,
        )

    def check(self, url: str) -> RemoteLocation:
        """Static checks, without network access. Raises ``UnsafeRepositoryURLError``."""
        if url.lower().startswith("file:"):
            raise UnsafeRepositoryURLError("file URLs are not remote repositories")
        location = parse_remote(url)

        if location.scheme not in self.allowed_schemes:
            allowed = ", ".join(sorted(self.allowed_schemes)) or "none"
            raise UnsafeRepositoryURLError(
                f"repository URL scheme {location.scheme!r} is not allowed (allowed: {allowed})"
            )
        if not self.allow_private_hosts:
            address = _ip(location.host)
            if address is not None and not address.is_global:
                raise UnsafeRepositoryURLError(
                    "repository host must not be a local or private network address"
                )
            if address is None and (
                location.host == "localhost"
                or location.host.endswith(_LOCAL_SUFFIXES)
                or "." not in location.host
            ):
                raise UnsafeRepositoryURLError(
                    "repository host must be a public host name, not a local network name"
                )
        if self.allowed_hosts is not None and location.host not in self.allowed_hosts:
            raise UnsafeRepositoryURLError(
                f"repository host {location.host!r} is not in the allowed hosts"
            )
        return location

    def resolve(self, location: RemoteLocation) -> list[str]:
        """Resolve the host and check every address. Called right before cloning."""
        if _ip(location.host) is not None:
            return [location.host]
        try:
            infos = self._resolver(location.host, location.effective_port, type=socket.SOCK_STREAM)
        except OSError:
            raise RemoteCloneError("repository host could not be resolved") from None
        addresses = sorted({info[4][0] for info in infos})
        if not addresses:
            raise RemoteCloneError("repository host could not be resolved")
        if not self.allow_private_hosts and any(
            not ipaddress.ip_address(address).is_global for address in addresses
        ):
            raise UnsafeRepositoryURLError(
                "repository host resolves to a local or private network address"
            )
        return addresses


# --- Cloning ------------------------------------------------------------------------------


def clone_command(
    git: str,
    location: RemoteLocation,
    addresses: list[str],
    destination: Path,
    *,
    branch: str | None,
    all_branches: bool,
    token: SecretStr | None,
    token_hosts: frozenset[str],
) -> tuple[list[str], dict[str, str]]:
    """The git command line and environment for a hardened clone.

    The token, if any, goes into the environment as an HTTP header scoped to the host, so
    it never appears in the command line (visible in process listings) or the URL.
    """
    config = {
        # Only the URL's own transport: no file://, ext:: or others, also not via
        # redirects or submodules.
        "protocol.allow": "never",
        f"protocol.{location.scheme}.allow": "always",
        "http.followRedirects": "false",
        "credential.helper": "",
        "core.askPass": "",
        "transfer.fsckObjects": "true",
    }
    if location.scheme in {"https", "http"} and _ip(location.host) is None:
        # Connect to the addresses the policy checked, not a fresh DNS answer.
        pinned = ",".join(f"[{a}]" if ":" in a else a for a in addresses)
        config["http.curloptResolve"] = f"{location.host}:{location.effective_port}:{pinned}"

    command = [git]
    for key, value in config.items():
        command += ["-c", f"{key}={value}"]
    command += ["clone", "--quiet", "--no-checkout"]
    if not all_branches:
        command.append("--single-branch")
    if branch is not None:
        command += ["--branch", branch]
    command += ["--", location.url, str(destination)]

    env = {
        **{key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        # Ignore the host's git configuration (insteadOf rewrites, helpers, hooks).
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GCM_INTERACTIVE": "never",
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o StrictHostKeyChecking=yes",
    }
    if token is not None and location.scheme == "https" and location.host in token_hosts:
        credentials = base64.b64encode(
            f"x-access-token:{token.get_secret_value()}".encode()
        ).decode()
        port = "" if location.port in (None, 443) else f":{location.port}"
        env.update(
            {
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": f"http.https://{location.host}{port}/.extraHeader",
                "GIT_CONFIG_VALUE_0": f"Authorization: Basic {credentials}",
            }
        )
    return command, env


def _directory_size(path: Path) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                continue
    return total


def _kill_tree(process: subprocess.Popen) -> None:
    """Stop git and its helpers (git-remote-https), which keep files open otherwise."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


def _remove_tree(path: Path) -> None:
    """Delete a clone. Git makes pack files read-only, and on Windows a killed helper may
    hold files for a moment, so clear the flag and retry."""

    def make_writable(function, target, _exc) -> None:  # type: ignore[no-untyped-def]
        os.chmod(target, stat.S_IWRITE)
        function(target)

    for attempt in range(5):
        try:
            shutil.rmtree(path, onexc=make_writable)
            return
        except FileNotFoundError:
            return
        except OSError:
            if attempt == 4:
                logger.error("Could not delete a temporary clone directory")
                raise
            time.sleep(0.2 * (attempt + 1))


class RemoteRepositoryCloner:
    def __init__(
        self,
        policy: RemoteRepositoryPolicy,
        *,
        timeout_seconds: float,
        max_size_bytes: int,
        work_dir: str | Path | None = None,
        token: SecretStr | None = None,
        token_hosts: frozenset[str] = frozenset(),
        git: str | None = None,
        poll_interval: float = 0.2,
    ) -> None:
        self.policy = policy
        self._timeout = timeout_seconds
        self._max_size = max_size_bytes
        self._work_dir = Path(work_dir) if work_dir else None
        self._token = token
        self._token_hosts = token_hosts
        self._git = git
        self._poll = poll_interval

    @classmethod
    def from_settings(
        cls, config: Settings = settings, *, use_token: bool = True
    ) -> RemoteRepositoryCloner:
        return cls(
            RemoteRepositoryPolicy.from_settings(config),
            timeout_seconds=config.scan_timeout_seconds,
            max_size_bytes=config.scan_remote_max_size_mb * 1024 * 1024,
            work_dir=config.scan_work_dir or None,
            token=config.scan_remote_token if use_token else None,
            token_hosts=_split_list(config.scan_remote_token_hosts),
        )

    @contextmanager
    def clone(
        self,
        url: str,
        *,
        branch: str | None = None,
        all_branches: bool = False,
    ) -> Iterator[Path]:
        """Clone ``url`` into a temporary directory, yield the clone, then delete it."""
        location = self.policy.check(url)
        addresses = self.policy.resolve(location)
        git = self._git or shutil.which("git")
        if git is None:
            raise RemoteCloneError("git executable not found")

        if self._work_dir is not None:
            self._work_dir.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="sentinel-clone-", dir=self._work_dir))
        try:
            destination = workdir / "repo"
            command, env = clone_command(
                git,
                location,
                addresses,
                destination,
                branch=branch,
                all_branches=all_branches,
                token=self._token,
                token_hosts=self._token_hosts,
            )
            self._run(command, env, destination)
            yield destination
        finally:
            _remove_tree(workdir)

    def _run(self, command: list[str], env: dict[str, str], destination: Path) -> None:
        started = time.monotonic()
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            # git's messages can echo the URL; they are not needed, so they are not kept.
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
        )
        try:
            while True:
                try:
                    returncode = process.wait(timeout=self._poll)
                    break
                except subprocess.TimeoutExpired:
                    pass
                if time.monotonic() - started > self._timeout:
                    _kill_tree(process)
                    raise TimeoutError("repository clone timed out")
                if _directory_size(destination) > self._max_size:
                    _kill_tree(process)
                    raise RemoteCloneError(self._size_message())
        finally:
            _kill_tree(process)

        if returncode != 0:
            logger.warning("git clone exited with status %d", returncode)
            raise RemoteCloneError("repository clone failed")
        if _directory_size(destination) > self._max_size:
            raise RemoteCloneError(self._size_message())

    def _size_message(self) -> str:
        megabytes, rest = divmod(self._max_size, 1024 * 1024)
        limit = f"{megabytes} MB" if megabytes and not rest else f"{self._max_size} bytes"
        return f"repository exceeds the size limit of {limit}"
