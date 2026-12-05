"""A local Git server for tests: no network access needed.

Serves bare repositories over Git's "dumb" HTTP protocol, which is plain static files
(after ``git update-server-info``), from a thread on 127.0.0.1. Records the requests it
receives so tests can check what git sent, such as an Authorization header.
"""

from __future__ import annotations

import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GIT_IDENTITY = ["-c", "user.name=Sentinel Test", "-c", "user.email=test@sentinel.local"]


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *GIT_IDENTITY, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def make_repository(path: Path, files: dict[str, str], message: str = "initial") -> Path:
    """A working repository with one commit containing ``files``."""
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    for name, content in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(content, encoding="utf-8", newline="\n")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", message)
    return path


def publish(source: Path, root: Path, name: str) -> Path:
    """Copy ``source`` into ``root/name`` as a bare repository servable over dumb HTTP."""
    bare = root / name
    git(root, "clone", "-q", "--bare", str(source), str(bare))
    git(bare, "update-server-info")
    return bare


@dataclass
class GitHttpServer:
    url: str
    requests: list[dict] = field(default_factory=list)
    delay: float = 0.0
    redirect_to: str | None = None


@contextmanager
def serve(root: Path) -> Iterator[GitHttpServer]:
    """Serve ``root`` on http://127.0.0.1:<free port>/."""
    state = GitHttpServer(url="")

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server naming
            state.requests.append(
                {"path": self.path, "authorization": self.headers.get("Authorization")}
            )
            if state.redirect_to is not None:
                self.send_response(302)
                self.send_header("Location", state.redirect_to + self.path)
                self.end_headers()
                return
            if state.delay:
                time.sleep(state.delay)
            super().do_GET()

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(root)))
    server.daemon_threads = True
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield state
    finally:
        server.shutdown()
        server.server_close()
