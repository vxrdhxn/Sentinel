# sentinel-sdk

Python client for the [Sentinel](../README.md) secret-governance API. Needs Python 3.11+
and `httpx`.

```bash
pip install ./sdk          # from a Sentinel checkout
```

```python
from sentinel_sdk import SentinelClient, ScanFailed

# SENTINEL_URL and SENTINEL_TOKEN (a personal API key), or pass them explicitly.
with SentinelClient.from_env() as sentinel:
    print(sentinel.me().email)

    scan = sentinel.scans.start("payments-service")  # exposure detected by Sentinel
    try:
        scan = sentinel.scans.wait(scan.id, timeout=600)
    except ScanFailed as failure:
        raise SystemExit(failure.scan.error)

    for finding in sentinel.findings.iter(repository="payments-service", status="discovered"):
        print(finding.severity, finding.location, finding.owner or "unowned")

    sentinel.findings.set_owner(finding.id, "payments-team")
    sentinel.findings.set_status(finding.id, "confirmed", comment="Rotating today")

    csv_report = sentinel.findings.export_csv(severity="critical")
    print(sentinel.governance.report()["compliant_count"])
```

## What it covers

| Resource | Methods |
|---|---|
| `client.targets` | `list`, `get`, `create`, `update`, `delete` |
| `client.scans` | `start`, `get`, `list`, `cancel`, `wait` |
| `client.findings` | `list` (one page), `iter` (all pages), `get`, `summary`, `set_status`, `set_owner`, `add_note`, `events`, `related`, `remediation`, `export_csv` |
| `client.governance` | `report`, `policies` |
| `client` | `me`, and `request(method, path, ...)` for any other endpoint |

Models (`Target`, `Scan`, `Finding`, `User`, `Page`) keep the full JSON in `.raw`, so new
API fields are usable before the SDK names them.

## Errors

Every error is a `SentinelError`. API errors are `ApiError` with `.status` and `.detail`,
as `Unauthorized` (401), `Forbidden` (403), `NotFound` (404), `Conflict` (409),
`ValidationFailed` (422, see `.field_errors()`) and `RateLimited` (429, `.retry_after`).
`scans.wait` raises `ScanFailed` or `ScanTimeout`.

The client refuses to send a token over plain `http://` except to localhost.

Other languages: generate a client from the API's OpenAPI document (`/openapi.json`); the
web frontend does this with `openapi-typescript`.
