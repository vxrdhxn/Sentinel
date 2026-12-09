# Plugins

Sentinel loads **scanners** and **scan notifiers** from installed Python packages, through
entry points. A plugin runs inside the API process with its permissions, so a plugin loads
only when its name is listed in the `PLUGINS` setting (comma-separated). Installed plugins
that are not listed show as *available* and stay inactive.

`plugins/sentinel-plugin-example` is a working example to copy.

## Declaring a plugin

```toml
[project.entry-points."sentinel.scanners"]
dotenv = "my_package.scanner:DotenvScanner"

[project.entry-points."sentinel.notifiers"]
log-summary = "my_package.notifier:LogSummaryNotifier"
```

The entry point name is the plugin's name: 1-64 lowercase letters, digits, `_` or `-`,
starting with a letter. Scanner plugins cannot use a built-in scanner's name (`git`,
`kubernetes`). The value is a callable that takes no arguments and returns the plugin
object (usually the class itself). Sentinel calls it once per scan for scanners, and once
per scan service for notifiers.

## Scanners

```python
class DotenvScanner:
    def scan(self, scan_input) -> list[dict]:
        root = scan_input.extra["repository_path"]  # the checkout being scanned
        ...
```

`scan_input` has `target_id`, and `extra` with `repository_path` (a local path, also for
remote targets, which Sentinel clones first and deletes afterwards), `repository_url`,
`scan_history` and, when set, `branch` and `default_branch`.

Return a list of `ScanResult` objects (`backend.app.scanners.models`) or dicts of the same
shape, so a plugin need not import Sentinel:

| Field | |
|---|---|
| `secret_type` | `aws_key`, `github_token`, `slack_token`, `private_key`, `generic_password` or `unknown` |
| `source` | the target id (`scan_input.target_id`) |
| `location` | `path` or `path:line`, relative to the repository |
| `confidence` | 0 to 1 |
| `metadata` | `{"scanner_name", "scanner_version", "detection_method"}` |
| optional | `present_in_current_tree`, `commit`, `commit_author`, `committed_at`, `value_fingerprint` |

Never return the secret value. To link a finding to the same value found elsewhere,
compute `value_fingerprint` with `backend.app.analysis.context.value_fingerprint`.

Results then go through the same pipeline as built-in ones: context analysis, risk
scoring, CODEOWNERS owners, persistence and remediation verification. A scanner that
raises, or returns something that is not a valid result, fails the scan with the generic
message "scanner execution failed"; the details are only logged by exception type.

Select a scanner plugin by name when starting a scan: `"scanners": ["git", "dotenv"]`.
Scanner plugins run on repository targets; Kubernetes targets use the built-in
`kubernetes` scanner only.

## Notifiers

```python
class LogSummaryNotifier:
    def scan_finished(self, record) -> None:
        record.job.id, record.job.target_id, record.execution.status, record.execution.finding_count
```

Called after every scan completes or fails, after webhooks and Git platform statuses.
Exceptions are caught and logged; they never change the scan's outcome.

## Checking what loaded

`GET /api/v1/plugins` (admins) and the **Plugins** section of the Settings page list each
installed plugin: *loaded*, *failed* (with the reason, such as `import failed
(ModuleNotFoundError)`), or *available* (installed, not in `PLUGINS`), plus names listed in
`PLUGINS` that no installed package provides. Plugins are discovered once, at the first
scan or listing after the API starts; restart the API after installing or enabling one.
