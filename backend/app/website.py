"""The built frontend, served by the API itself.

Usually nginx serves the app and proxies ``/api`` (``frontend/Dockerfile``). Where only one
small container may run, ``WEB_DIR`` names the directory of the built app instead, and the
API answers with it whenever no route of its own matches. The rules are nginx's: hashed
files in ``/assets/`` are cached for a year, and every other path without a file is a page
of the app, so it gets ``index.html``.

Files are compressed when the image is built (``app.js.gz`` beside ``app.js``), not on each
request. API responses are never compressed: with secrets next to user input that can leak
them (BREACH).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

INDEX = "index.html"
ASSETS = "assets/"


class Website:
    """ASGI app for requests no API route matched. ``not_found`` answers what is not a page."""

    def __init__(self, directory: str, not_found: ASGIApp) -> None:
        if not (Path(directory) / INDEX).is_file():
            raise RuntimeError(f"WEB_DIR has no {INDEX}: {directory}")
        self._files = StaticFiles(directory=directory)
        self._not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in {"GET", "HEAD"}:
            await self._not_found(scope, receive, send)
            return
        name = scope["path"].lstrip("/")
        if name == "api" or name.startswith("api/"):
            await self._not_found(scope, receive, send)
            return

        response = await self._find(name, scope)
        if response is not None and name.startswith(ASSETS):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif name.startswith(ASSETS):
            await self._not_found(scope, receive, send)
            return
        else:
            response = response or await self._files.get_response(INDEX, scope)
            response.headers["Cache-Control"] = "no-cache"
        await response(scope, receive, send)

    async def _find(self, name: str, scope: Scope) -> Response | None:
        """The file, compressed if the browser accepts that. None if there is no such file."""
        name = name or INDEX
        compressed = await self._file(f"{name}.gz", scope)
        accepted = dict(scope["headers"]).get(b"accept-encoding", b"")
        if compressed is None or b"gzip" not in accepted:
            response = await self._file(name, scope)
        else:
            response = compressed
            response.headers["Content-Encoding"] = "gzip"
        if compressed is not None and response is not None:
            response.headers["Vary"] = "Accept-Encoding"
        return response

    async def _file(self, name: str, scope: Scope) -> Response | None:
        try:
            return await self._files.get_response(name, scope)
        except HTTPException:
            return None


def serve_website(app: FastAPI, directory: str) -> None:
    """Answer with the website wherever the API would answer 404. Does nothing without one."""
    if directory:
        app.router.default = Website(directory, app.router.default)
