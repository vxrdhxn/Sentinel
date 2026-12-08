#!/usr/bin/env python3
"""Sentinel command-line client (#152).

A single file that needs only the Python standard library (3.11+), so a CI pipeline can
copy it and run it without installing anything:

    export SENTINEL_URL=https://sentinel.example.com
    export SENTINEL_TOKEN=snt_...          # an API key (see "API keys" in the README)
    python sentinel.py scan payments-service --fail-on high

Exit codes: 0 success; 1 open findings at or above ``--fail-on``; 2 the scan failed, was
cancelled or timed out; 3 a usage, configuration or API error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, TextIO

__version__ = "1.0.0"

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_SCAN_FAILED = 2
EXIT_ERROR = 3

SEVERITIES = ("low", "medium", "high", "critical")
OPEN_STATUSES = ("discovered", "confirmed")
STATUSES = ("discovered", "confirmed", "false_positive", "remediated")
FINISHED = {"completed", "failed", "cancelled"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class CliError(Exception):
    """A problem to report to the user; ``exit_code`` says how the process ends."""

    def __init__(self, message: str, exit_code: int = EXIT_ERROR) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True)
class Response:
    status: int
    body: Any


# (method, url, headers, body) -> Response. Replaced in tests.
Transport = Callable[[str, str, dict[str, str], bytes | None], Response]


def urllib_transport(
    method: str, url: str, headers: dict[str, str], body: bytes | None
) -> Response:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:  # noqa: S310 - URL checked
            raw = reply.read()
            status = reply.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise CliError(f"could not reach Sentinel at {url.split('/api/')[0]}: {reason}") from None
    try:
        parsed = json.loads(raw) if raw else None
    except ValueError:
        parsed = None
    return Response(status, parsed)


class Client:
    def __init__(self, base_url: str, token: str, transport: Transport = urllib_transport) -> None:
        parts = urllib.parse.urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise CliError(
                "SENTINEL_URL must be an http(s) URL, such as https://sentinel.example.com"
            )
        if parts.scheme == "http" and parts.hostname not in LOCAL_HOSTS:
            raise CliError("refusing to send the token over plain http; use an https SENTINEL_URL")
        if not token:
            raise CliError("set SENTINEL_TOKEN (an API key) or pass --token")
        self.base_url = base_url.rstrip("/")
        self._token = token
        self._transport = transport

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        query = {key: value for key, value in (params or {}).items() if value is not None}
        url = f"{self.base_url}/api/v1{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "User-Agent": f"sentinel-cli/{__version__}",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        response = self._transport(method, url, headers, data)
        if 200 <= response.status < 300:
            return response.body
        raise CliError(_error_message(response))

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params=params)


def _error_message(response: Response) -> str:
    detail = response.body.get("detail") if isinstance(response.body, dict) else None
    if response.status == 401:
        return "the token was rejected (401): check SENTINEL_TOKEN"
    if response.status == 403:
        return "permission denied (403): your role does not allow this"
    if isinstance(detail, str):
        return f"{detail} ({response.status})"
    if isinstance(detail, list) and detail and isinstance(detail[0], dict):
        first = detail[0]
        where = ".".join(str(part) for part in first.get("loc", [])[1:])
        return f"invalid request: {where} {first.get('msg', '')} ({response.status})".strip()
    return f"Sentinel answered with HTTP {response.status}"


# --- output ---------------------------------------------------------------------------


def print_table(rows: Sequence[Sequence[object]], headers: Sequence[str], out: TextIO) -> None:
    cells = [[("" if value is None else str(value)) for value in row] for row in rows]
    widths = [max(len(headers[i]), *(len(row[i]) for row in cells)) for i in range(len(headers))]
    line = "  ".join(header.upper().ljust(widths[i]) for i, header in enumerate(headers))
    print(line.rstrip(), file=out)
    for row in cells:
        print("  ".join(value.ljust(widths[i]) for i, value in enumerate(row)).rstrip(), file=out)


def print_json(value: object, out: TextIO) -> None:
    print(json.dumps(value, indent=2, sort_keys=True), file=out)


# --- commands -------------------------------------------------------------------------


def open_findings_at_or_above(client: Client, target: str, threshold: str) -> dict[str, int]:
    """Open findings for ``target`` per severity, for every severity at or above ``threshold``.

    The findings list filters one severity and one status at a time, so this asks for the
    total of each combination; only counts are transferred.
    """
    counts: dict[str, int] = {}
    for severity in SEVERITIES[SEVERITIES.index(threshold) :]:
        counts[severity] = sum(
            int(
                client.get(
                    "/findings", severity=severity, status=status, repository=target, limit=1
                )["total"]
            )
            for status in OPEN_STATUSES
        )
    return counts


def cmd_scan(
    client: Client,
    args: argparse.Namespace,
    out: TextIO,
    err: TextIO,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    scan = client.request("POST", "/scans", body={"target_id": args.target})
    scan_id = scan["scan_id"]
    print(f"Started scan {scan_id} of {args.target}", file=err)
    if not args.wait:
        if args.json:
            print_json(scan, out)
        else:
            print(scan_id, file=out)
        return EXIT_OK

    deadline = clock() + args.timeout
    status = client.get(f"/scans/{scan_id}")
    while status["status"] not in FINISHED:
        if clock() >= deadline:
            raise CliError(
                f"scan {scan_id} did not finish within {args.timeout} seconds", EXIT_SCAN_FAILED
            )
        sleep(args.poll_interval)
        status = client.get(f"/scans/{scan_id}")

    result: dict[str, Any] = {"scan": status, "fail_on": args.fail_on, "open_findings": None}
    if status["status"] != "completed":
        reason = status.get("error") or status["status"]
        if args.json:
            print_json(result, out)
        print(f"Scan {scan_id} {status['status']}: {reason}", file=err)
        return EXIT_SCAN_FAILED

    print(f"Scan {scan_id} completed with {status['finding_count']} finding(s)", file=err)
    if args.fail_on == "none":
        if args.json:
            print_json(result, out)
        return EXIT_OK

    counts = open_findings_at_or_above(client, args.target, args.fail_on)
    result["open_findings"] = counts
    total = sum(counts.values())
    if args.json:
        print_json(result, out)
    else:
        summary = ", ".join(f"{count} {severity}" for severity, count in reversed(counts.items()))
        print(f"Open findings at or above {args.fail_on}: {total} ({summary})", file=out)
    if total > 0:
        print(f"Failing: {total} open finding(s) at or above {args.fail_on}", file=err)
        return EXIT_FINDINGS
    return EXIT_OK


def _location(item: dict[str, Any]) -> str:
    path = item.get("file_path") or ""
    line = item.get("line_number")
    return f"{path}:{line}" if path and line else path


def cmd_findings(client: Client, args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    page = client.get(
        "/findings",
        severity=args.severity,
        status=args.status,
        repository=args.target,
        q=args.search,
        limit=args.limit,
    )
    if args.json:
        print_json(page, out)
        return EXIT_OK
    rows = [
        (
            item["severity"],
            item["status"],
            item.get("secret_type"),
            item["repository"],
            _location(item),
            item.get("owner"),
        )
        for item in page["items"]
    ]
    print_table(rows, ["severity", "status", "type", "target", "location", "owner"], out)
    print(f"{len(rows)} of {page['total']} finding(s)", file=err)
    return EXIT_OK


def cmd_targets(client: Client, args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    targets = client.get("/targets")
    if args.json:
        print_json(targets, out)
        return EXIT_OK
    items = targets["items"] if isinstance(targets, dict) else targets
    print_table([(t["id"], t["provider"], t["url"]) for t in items], ["id", "provider", "url"], out)
    return EXIT_OK


def cmd_whoami(client: Client, args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    me = client.get("/auth/me")
    if args.json:
        print_json(me, out)
    else:
        print(f"{me['email']} ({me['role']}) on {client.base_url}", file=out)
    return EXIT_OK


# --- entry point ----------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sentinel",
        description="Command-line client for the Sentinel API.",
        epilog="Exit codes: 0 ok, 1 findings at or above --fail-on, 2 scan failed, 3 error.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--url", default=None, help="Sentinel address (default: $SENTINEL_URL)")
    parser.add_argument(
        "--token",
        default=None,
        help="API key or token (default: $SENTINEL_TOKEN; prefer the variable, "
        "since arguments are visible to other processes)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    commands = parser.add_subparsers(dest="command", required=True)

    scan = commands.add_parser("scan", help="start a scan and wait for its result")
    scan.add_argument("target", help="repository target id")
    scan.add_argument(
        "--fail-on",
        choices=(*SEVERITIES, "none"),
        default="high",
        help="exit 1 if open findings at or above this severity remain (default: high)",
    )
    scan.add_argument(
        "--no-wait",
        dest="wait",
        action="store_false",
        help="start the scan and print its id without waiting",
    )
    scan.add_argument("--timeout", type=int, default=1800, help="seconds to wait (default: 1800)")
    scan.add_argument("--poll-interval", type=float, default=5.0, help=argparse.SUPPRESS)
    scan.set_defaults(handler=cmd_scan)

    findings = commands.add_parser("findings", help="list findings")
    findings.add_argument("--severity", choices=SEVERITIES)
    findings.add_argument("--status", choices=STATUSES)
    findings.add_argument("--target", help="only this target's findings")
    findings.add_argument("--search", help="text in the target, file path, owner or secret type")
    findings.add_argument(
        "--limit",
        type=int,
        default=50,
        choices=range(1, 201),
        metavar="1-200",
        help="how many to show (default: 50)",
    )
    findings.set_defaults(handler=cmd_findings)

    targets = commands.add_parser("targets", help="list repository targets")
    targets.set_defaults(handler=cmd_targets)

    whoami = commands.add_parser("whoami", help="show who the token belongs to")
    whoami.set_defaults(handler=cmd_whoami)
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    transport: Transport = urllib_transport,
    out: TextIO | None = None,
    err: TextIO | None = None,
    environ: dict[str, str] | None = None,
) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    environ = os.environ if environ is None else environ  # type: ignore[assignment]
    args = build_parser().parse_args(argv)
    url = args.url or environ.get("SENTINEL_URL")
    token = args.token or environ.get("SENTINEL_TOKEN", "")
    try:
        if not url:
            raise CliError("set SENTINEL_URL or pass --url")
        client = Client(url, token, transport)
        return int(args.handler(client, args, out, err))
    except CliError as exc:
        print(f"sentinel: {exc}", file=err)
        return exc.exit_code
    except (KeyError, TypeError):
        print("sentinel: unexpected response from the Sentinel API", file=err)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
