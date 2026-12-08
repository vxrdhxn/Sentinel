"""The command-line client (#152), against a fake Sentinel API. No network access."""

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

CLI_PATH = Path(__file__).resolve().parents[2] / "cli" / "sentinel.py"
spec = importlib.util.spec_from_file_location("sentinel_cli", CLI_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
sys.modules["sentinel_cli"] = cli  # dataclasses look their module up here
spec.loader.exec_module(cli)

ENV = {"SENTINEL_URL": "https://sentinel.example.com", "SENTINEL_TOKEN": "snt_test-key"}
SCAN_ID = "11111111-1111-4111-8111-111111111111"


class FakeApi:
    """Answers like the Sentinel API and records every request."""

    def __init__(self, *, final_status: str = "completed", open_counts=None, polls: int = 2):  # type: ignore[no-untyped-def]
        self.final_status = final_status
        # {(severity, status): total}
        self.open_counts = open_counts or {}
        self.polls_left = polls
        self.requests: list[tuple[str, str, dict, dict | None]] = []

    def __call__(self, method, url, headers, body):  # type: ignore[no-untyped-def]
        parts = urlsplit(url)
        query = {key: values[0] for key, values in parse_qs(parts.query).items()}
        payload = json.loads(body) if body else None
        self.requests.append((method, parts.path, query, payload))
        assert headers["Authorization"] == "Bearer snt_test-key"
        path = parts.path.removeprefix("/api/v1")

        if (method, path) == ("POST", "/scans"):
            if payload["target_id"] == "missing":
                return cli.Response(404, {"detail": "Target not found"})
            return cli.Response(
                202, {"scan_id": SCAN_ID, "target_id": payload["target_id"], "status": "pending"}
            )
        if (method, path) == ("GET", f"/scans/{SCAN_ID}"):
            done = self.polls_left <= 0
            self.polls_left -= 1
            status = self.final_status if done else "running"
            return cli.Response(
                200,
                {
                    "scan_id": SCAN_ID,
                    "status": status,
                    "finding_count": 4,
                    "error": "scanner timed out" if status == "failed" else None,
                },
            )
        if (method, path) == ("GET", "/findings"):
            if query.get("limit") == "1":
                total = self.open_counts.get((query["severity"], query["status"]), 0)
                return cli.Response(200, {"items": [], "total": total})
            item = {
                "severity": "high",
                "status": "discovered",
                "secret_type": "aws_access_key",
                "repository": "payments-service",
                "file_path": "config/.env",
                "line_number": 3,
                "owner": None,
            }
            return cli.Response(200, {"items": [item], "total": 7})
        if (method, path) == ("GET", "/targets"):
            return cli.Response(
                200,
                {"items": [{"id": "payments-service", "provider": "github", "url": "https://x"}]},
            )
        if (method, path) == ("GET", "/auth/me"):
            return cli.Response(200, {"email": "ci@example.com", "role": "analyst"})
        return cli.Response(404, {"detail": "Not Found"})


def run(api: FakeApi, *argv: str, env: dict | None = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(
        [*argv[:1], *argv[1:]] if argv else [],
        transport=api,
        out=out,
        err=err,
        environ=ENV if env is None else env,
    )
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(cli.time, "sleep", lambda seconds: None)


def scan(api: FakeApi, *extra: str) -> tuple[int, str, str]:
    return run(api, "scan", "payments-service", "--poll-interval", "0", *extra)


# --- scan as a CI gate ----------------------------------------------------------------


def test_scan_passes_without_open_findings_at_the_threshold() -> None:
    api = FakeApi(open_counts={("medium", "discovered"): 5})

    code, out, err = scan(api, "--fail-on", "high")

    assert code == cli.EXIT_OK
    assert "Open findings at or above high: 0 (0 critical, 0 high)" in out
    assert f"Scan {SCAN_ID} completed with 4 finding(s)" in err
    asked = {(q["severity"], q["status"]) for m, p, q, _ in api.requests if q.get("limit") == "1"}
    assert asked == {(s, st) for s in ("high", "critical") for st in ("discovered", "confirmed")}
    assert all(q["repository"] == "payments-service" for _, _, q, _ in api.requests if q)


def test_scan_fails_the_build_on_open_findings_at_or_above_the_threshold() -> None:
    api = FakeApi(open_counts={("critical", "confirmed"): 1, ("high", "discovered"): 2})

    code, out, err = scan(api, "--fail-on", "high")

    assert code == cli.EXIT_FINDINGS
    assert "3 (1 critical, 2 high)" in out
    assert "Failing: 3 open finding(s) at or above high" in err


def test_fail_on_none_never_counts_findings() -> None:
    api = FakeApi(open_counts={("critical", "confirmed"): 9})

    code, _, _ = scan(api, "--fail-on", "none")

    assert code == cli.EXIT_OK
    assert not any(path.endswith("/findings") for _, path, _, _ in api.requests)


@pytest.mark.parametrize("final_status", ["failed", "cancelled"])
def test_unsuccessful_scan_exits_2(final_status: str) -> None:
    code, _, err = scan(FakeApi(final_status=final_status))

    assert code == cli.EXIT_SCAN_FAILED
    assert f"Scan {SCAN_ID} {final_status}" in err


def test_scan_timeout_exits_2() -> None:
    code, _, err = scan(FakeApi(polls=10_000), "--timeout", "0")

    assert code == cli.EXIT_SCAN_FAILED
    assert "did not finish within 0 seconds" in err


def test_no_wait_prints_the_scan_id() -> None:
    api = FakeApi()

    code, out, _ = scan(api, "--no-wait")

    assert code == cli.EXIT_OK
    assert out.strip() == SCAN_ID
    assert [m for m, *_ in api.requests] == ["POST"]


def test_scan_json_output() -> None:
    code, out, _ = run(
        FakeApi(open_counts={("high", "confirmed"): 1}),
        "--json",
        "scan",
        "payments-service",
        "--poll-interval",
        "0",
    )

    result = json.loads(out)
    assert code == cli.EXIT_FINDINGS
    assert result["scan"]["status"] == "completed"
    assert result["open_findings"] == {"high": 1, "critical": 0}


def test_api_errors_exit_3_with_the_detail() -> None:
    code, _, err = run(FakeApi(), "scan", "missing")

    assert code == cli.EXIT_ERROR
    assert err.strip() == "sentinel: Target not found (404)"


# --- other commands -------------------------------------------------------------------


def test_findings_table_and_filters() -> None:
    api = FakeApi()

    code, out, err = run(api, "findings", "--severity", "high", "--target", "payments-service")

    assert code == cli.EXIT_OK
    assert out.splitlines()[0].split() == [
        "SEVERITY",
        "STATUS",
        "TYPE",
        "TARGET",
        "LOCATION",
        "OWNER",
    ]
    assert "config/.env:3" in out
    assert "1 of 7 finding(s)" in err
    [(_, _, query, _)] = api.requests
    assert query == {"severity": "high", "repository": "payments-service", "limit": "50"}


def test_targets_and_whoami() -> None:
    assert "payments-service  github" in run(FakeApi(), "targets")[1]
    assert run(FakeApi(), "whoami")[1].strip() == (
        "ci@example.com (analyst) on https://sentinel.example.com"
    )


# --- configuration and safety ---------------------------------------------------------


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({}, "set SENTINEL_URL or pass --url"),
        ({"SENTINEL_URL": "https://sentinel.example.com"}, "set SENTINEL_TOKEN"),
        (
            {"SENTINEL_URL": "http://sentinel.example.com", "SENTINEL_TOKEN": "snt_x"},
            "refusing to send the token over plain http",
        ),
        ({"SENTINEL_URL": "ftp://x", "SENTINEL_TOKEN": "snt_x"}, "must be an http(s) URL"),
    ],
)
def test_configuration_errors(env: dict, message: str) -> None:
    api = FakeApi()

    code, _, err = run(api, "whoami", env=env)

    assert code == cli.EXIT_ERROR
    assert message in err
    assert api.requests == []


def test_plain_http_is_allowed_for_localhost() -> None:
    env = {"SENTINEL_URL": "http://localhost:8000", "SENTINEL_TOKEN": "snt_test-key"}

    assert run(FakeApi(), "whoami", env=env)[0] == cli.EXIT_OK


def test_rejected_token_is_explained_without_echoing_it() -> None:
    def unauthorized(method, url, headers, body):  # type: ignore[no-untyped-def]
        return cli.Response(401, {"detail": "Invalid or expired authentication token"})

    out, err = io.StringIO(), io.StringIO()
    code = cli.main(["whoami"], transport=unauthorized, out=out, err=err, environ=ENV)

    assert code == cli.EXIT_ERROR
    assert "check SENTINEL_TOKEN" in err.getvalue()
    assert "snt_test-key" not in out.getvalue() + err.getvalue()


def test_runs_as_a_standalone_script_with_only_the_standard_library() -> None:
    result = subprocess.run(
        [sys.executable, "-I", str(CLI_PATH), "--version"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == f"sentinel {cli.__version__}"
