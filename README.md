# Sentinel

> An AI-assisted, cloud-native secret discovery, governance, and lifecycle management platform.

Sentinel is an open-source security platform being developed to discover, classify, analyze, and manage exposed secrets across software environments.

The project follows an issue-driven development workflow, with backend services, scanning capabilities, risk analysis, APIs, and a frontend dashboard developed incrementally.

## Table of Contents

- [Current Capabilities](#current-capabilities)
- [Planned Capabilities](#planned-capabilities)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Getting Started](#getting-started)
- [Documentation](#documentation)
- [Known Limitations](#known-limitations)
- [Contributing](#contributing)
- [License](#license)

---

## Current Capabilities

The following capabilities have been established in the project:

### Backend and Data Management
- Backend application foundation
- Database models and persistence layer
- Repository scan target model
- Finding lifecycle and status transitions
- Remediation verification: rescans verify remediated findings and reopen regressions

### Scanning
- Git repository scanning, of mounted directories and of remote repositories by HTTPS URL
- Scan configuration and scanner selection
- End-to-end Git scanning workflow

### Analysis
- Finding normalization
- Risk scoring

### REST APIs
- Findings API
- Repository scan targets API
- Scan history API
- Token authentication and role-based access control (admin, analyst, viewer)

### Frontend Foundation
- Frontend application bootstrap
- Application layout and navigation
- Frontend routing
- Frontend API type generation from OpenAPI

---

## Planned Capabilities

The following areas are part of the broader project roadmap and should not be considered fully implemented:

- Advanced secret detection
- Cloud integrations, including AWS
- Kubernetes scanning
- AI-assisted classification and context analysis
- Ownership mapping and remediation recommendations
- Advanced dashboard visualizations
- Compliance reporting and notifications

See [docs/roadmap.md](docs/roadmap.md) and [docs/tasks.md](docs/tasks.md) for development progress.

---

## Architecture

Sentinel is being developed around the following logical workflow:

1. Repository scan targets are configured.
2. The scanner executes the selected scanning workflow.
3. Detected findings are normalized.
4. Findings are assessed using risk scoring.
5. Scan and finding information is persisted.
6. REST APIs expose the available information to clients.
7. The frontend consumes API contracts generated from OpenAPI.

The architecture is evolving as new features are implemented.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Frontend | Next.js, React, Tailwind CSS |
| API Specification | OpenAPI |
| Cloud (planned) | AWS |
| Infrastructure (planned) | Docker, Kubernetes, Terraform |
| CI/CD | GitHub Actions |

---

## Getting Started

### Prerequisites

- Git
- Python
- Node.js and npm (for frontend development)
- PostgreSQL (for database-backed development)

### Clone the repository

```bash
git clone https://github.com/vxrdhxn/Sentinel.git
cd Sentinel
```

### Run Sentinel with Docker

Requires Docker with Compose v2.24 or later. One command starts PostgreSQL, the API (with Gitleaks 8.30.1 inside the image) and the frontend:

```bash
docker compose up -d --build --wait
```

- Open the app at <http://localhost:8080> (set `SENTINEL_WEB_PORT` to use another port). nginx serves the built frontend as a non-root user and proxies `/api` to the API, so the browser talks to a single origin and the API needs no CORS setup.
- The API also listens directly on <http://localhost:8000> (`/health`, `/docs`). PostgreSQL is published on `localhost:5433`.
- The frontend starts once the API is healthy; its container is healthy when nginx serves the app.
- Database migrations run automatically when the API container starts. Set `RUN_MIGRATIONS=false` to skip them and run `docker compose run --rm backend alembic upgrade head` yourself.
- Settings such as `JWT_SECRET_KEY` are read from an optional `.env` file. `DATABASE_URL` and `SCAN_ALLOWED_BASE_DIRS` are set by Compose.
- Repositories to scan go in `./repos`, mounted read-only at `/repos` (set `SENTINEL_REPOS_DIR` to use another directory). Register a target with the URL `/repos/<name>`. Mount only repositories you trust: their repository-local Git configuration is honoured during scans.
- Remote repositories can be registered by URL, for example `https://github.com/org/repo.git`. Each scan clones into a temporary directory that is deleted afterwards, whether the scan succeeds or fails. See "Scanning remote repositories" below.

For production, use `docker-compose.prod.yml` or the Kubernetes manifests in `deploy/kubernetes`; see [docs/deployment.md](docs/deployment.md).

Create the first admin inside the container, then sign in at <http://localhost:8080>:

```bash
docker compose exec backend python -m backend.scripts.manage_users create admin@example.com --role admin
```

Or fill the database with demo data instead: three users (`admin@example.com`, `analyst@example.com` and `viewer@example.com`, password `sentinel-dev-password`), three targets, their scans and triaged findings. It creates only what is missing and refuses to run with `ENVIRONMENT=production`:

```bash
docker compose exec backend python -m backend.scripts.seed_dev_data
```

`scripts/container-smoke-test.sh` checks the running stack end to end: it creates a throwaway repository with a synthetic key, scans it through the API and verifies the finding, then loads the app from the frontend and signs in and lists findings through its `/api` proxy. CI builds both images and runs the same check.

### API hardening

- **Login throttling.** Failed sign-ins are counted per client IP and per account over a sliding window. Past the limit, `POST /api/v1/auth/login` answers `429` with a `Retry-After` header, even for the right password, until the window frees up. A successful sign-in clears the account's count, not the IP's. Counts are kept in memory (one API worker).
- **Security headers** on API responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: frame-ancestors 'none'`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on `/api/` and authenticated responses, and `Strict-Transport-Security` on HTTPS responses.
- **CORS** is off unless `CORS_ALLOWED_ORIGINS` lists origins; `*` is refused. The frontend container calls the API on its own origin, so it needs none; set it for `npm run dev` against a separate API, e.g. `http://localhost:5173`.
- **Behind a proxy**, the API sees each client's address only if uvicorn trusts the proxy (`FORWARDED_ALLOW_IPS`). Compose trusts Docker's private ranges (`SENTINEL_TRUSTED_PROXIES` overrides them) so throttling works through the frontend. Anyone who can reach the API port from those ranges can set `X-Forwarded-For`, so in production publish only the frontend or narrow the setting to the proxy's address.

| Setting | Default | Meaning |
|---|---|---|
| `LOGIN_RATE_LIMIT_ENABLED` | `true` | Turn login throttling off (for example in tests) |
| `LOGIN_MAX_FAILURES_PER_ACCOUNT` | `5` | Failed sign-ins per account within the window |
| `LOGIN_MAX_FAILURES_PER_IP` | `20` | Failed sign-ins per client IP within the window |
| `LOGIN_FAILURE_WINDOW_SECONDS` | `900` | Sliding window length |
| `CORS_ALLOWED_ORIGINS` | empty | Comma-separated origins allowed cross-origin |
| `HSTS_MAX_AGE_SECONDS` | `31536000` | HSTS max-age on HTTPS responses; `0` turns it off |

### Production settings

With `ENVIRONMENT=production` the API refuses to start, listing every problem, if:

- `JWT_SECRET_KEY` is the development default or shorter than 32 characters. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `DATABASE_URL` still uses the default `postgres:postgres` credentials.
- `LOGIN_RATE_LIMIT_ENABLED` is `false`.

The error names the settings but never their values. Other environments keep the development defaults.

### Metrics

`GET /metrics` serves Prometheus metrics on the API port:

| Metric | Labels |
|---|---|
| `sentinel_http_requests_total`, `sentinel_http_request_duration_seconds` | `method`, `route` (the route template, such as `/api/v1/findings/{finding_id}`; unknown paths are `<unmatched>`), `status` |
| `sentinel_scans_total`, `sentinel_scan_duration_seconds` | `status` (`completed`, `failed`, `cancelled`) |
| `sentinel_findings` | `severity`, `status` (counted in the database at each scrape) |

The frontend container does not proxy `/metrics`, so it is reachable only on the API port. Set `METRICS_TOKEN` to require `Authorization: Bearer <token>` from the scraper, or `METRICS_ENABLED=false` to turn the endpoint off. Request and scan counters are per process; `sentinel_findings` is the same from every process.

### Tracing

With `TRACING_ENABLED=true`, the API sends OpenTelemetry traces over OTLP/HTTP to `OTEL_EXPORTER_OTLP_ENDPOINT` (default `http://localhost:4318`; the other standard `OTEL_EXPORTER_OTLP_*` variables work too). `TRACING_SERVICE_NAME` (default `sentinel-api`) names the service, and `TRACING_SAMPLE_RATIO` (0–1, default 1) samples new traces while following the caller's sampling decision.

- **Requests:** one span per API request (not `/health` or `/metrics`), with SQL statements as child spans.
- **Scans:** each scan is a `scan.execute` trace with its id, target, status and finding count, and child spans for `scan.clone`, `scan.scanner` (scanner and result count), `scan.record_findings` and `scan.notify`.
- **Logs:** while a span is active, JSON log lines include `trace_id` and `span_id`.

Traces carry no secret material. Request headers (including `Authorization`) are not recorded. Query strings are removed from URLs, and SQL statements keep their placeholders, not their values. Exceptions are recorded by type only, never by message, because messages can quote scanned text or row values. Outgoing HTTP calls (webhooks) are not traced, because a webhook URL can itself be a credential.

To look at traces locally, start the Jaeger service, set `TRACING_ENABLED=true` in `.env`, and open http://localhost:16686:

```bash
docker compose --profile tracing up -d
```

### Custom detection rules

Admins can add rules for secrets Gitleaks does not recognize, such as internal token formats, on the **Rules** page or with `POST /api/v1/rules` (`id`, `description`, `regex`, optional `keywords` and minimum `entropy`). Every scan runs Gitleaks' built-in rules (or the config named by `GITLEAKS_CONFIG`) plus the enabled custom rules. Findings from a custom rule show `sentinel-custom-<id>` as their detection method.

Gitleaks compiles regexes with Go's RE2 engine, so rules with lookarounds, backreferences, atomic groups or possessive quantifiers are rejected, as are patterns that match empty text. Keywords make scans faster: Gitleaks only applies the regex to text containing one of them.

### Secret validation

With `SECRET_VALIDATION_ENABLED=true`, a scan asks the provider that issued each detected token whether the token still works, using a read-only identity endpoint:

| Credential (Gitleaks rule) | Request |
|---|---|
| GitHub tokens (`github-pat`, `github-fine-grained-pat`, `github-oauth`, `github-app-token`) | `GET https://api.github.com/user` |
| GitLab personal access tokens (`gitlab-pat`) | `GET https://gitlab.com/api/v4/user` |
| Slack tokens (`slack-bot-token`, `slack-user-token`, legacy tokens) | `POST https://slack.com/api/auth.test` |

The result is stored on the finding as `liveness`: `active` (accepted), `inactive` (rejected, revoked or expired) or `unknown` (network error, rate limit or unexpected answer). Findings of other kinds, and findings from scans with validation off, stay `null`, and a scan that does not check keeps the previous result. An active credential gets a confidence of 1.0, so its risk is scored as a certain detection. The API accepts `liveness` as a findings filter, the finding page shows the result, and the CSV export includes it.

**Validation sends the token to its provider**, and the provider records the request, so the setting is off by default. Only the hosts above are contacted. Redirects are not followed, each check times out after `SECRET_VALIDATION_TIMEOUT_SECONDS` (5), and a scan checks at most `SECRET_VALIDATION_MAX_CHECKS` (50) distinct tokens. Up to 4 checks run at once. The token is held in memory only while it is checked, and is never stored, logged or returned. GitHub Enterprise and self-managed GitLab are not checked, and neither are AWS keys.

### Context analysis

Every scan records where each finding lives and how it got there, shown in the **Context** panel of a finding:

- **File type**: test, example or template, documentation, CI/CD pipeline, infrastructure as code, deployment, configuration, source code or other, from the path. Findings in CI/CD, infrastructure and deployment files can reach systems directly, so they are scored with the resource-impact factor (see [docs/risk-scoring.md](docs/risk-scoring.md)).
- **In current code**: whether the latest scan saw it in the current tree, or only in Git history (deleting the file then does not help: rotate the credential).
- **Introduced**: the earliest commit known to contain it, with its author and date, from Gitleaks.
- **Same secret elsewhere**: other findings with the same value, in other files, branches or repositories (`GET /api/v1/findings/{id}/related`). Occurrences are linked by an HMAC-SHA256 fingerprint of the value, keyed with `SECRET_FINGERPRINT_KEY` (default: `JWT_SECRET_KEY`). The value itself is never stored, and the fingerprint is never returned. Changing the key stops linking occurrences found before the change to those found after it.

The API returns `file_context`, `in_current_tree`, `commit_sha`, `commit_author` and `committed_at` with each finding. Findings recorded before this feature get their context at their next scan.

### Exposure analysis

Exposure (who can read the repository) is the largest risk factor: up to 25 points for a public repository. A scan started without an `exposure` works it out:

- a repository on the Sentinel server's filesystem is `local`;
- a repository on github.com, gitlab.com or bitbucket.org is `public` if the provider's API shows it publicly to an anonymous caller, and `internal` if it is private or hidden;
- otherwise, or if the provider cannot be reached, `internal` is assumed.

Only the provider's fixed API host is contacted, anonymously, with the repository's owner and name (never its contents), and redirects are not followed. `EXPOSURE_DETECTION_ENABLED=false` turns this off; scans then assume `internal`. Choosing an exposure on the **Start a scan** form, or sending `exposure`, overrides the detection. Each scan records the exposure it scored with, where it came from (`requested`, `detected` or `default`) and why: `exposure`, `exposure_source` and `exposure_reason` on `GET /api/v1/scans/{id}`, shown on the scan page.

### Finding owners from CODEOWNERS

When a scanned repository has a CODEOWNERS file (`.github/CODEOWNERS`, `CODEOWNERS` or `docs/CODEOWNERS`, read at `HEAD`), each finding without an owner gets the owners of its file, following GitHub's matching rules (the last matching line wins). The change appears in the finding's activity as made by `codeowners`. Owners that people set are never replaced. A missing, unreadable or oversized (over 3 MB) file is ignored, and never fails a scan.

### Logging

`LOG_LEVEL` (default `INFO`) and `LOG_FORMAT` control the API's logs, uvicorn's included. `LOG_FORMAT=text` (default) is readable in a terminal; `json` writes one JSON object per line (`timestamp`, `level`, `logger`, `message`, `request_id`, `trace_id` and `span_id` when [tracing](#tracing) is on, plus any extra fields and `exception`) for log collectors.

Every request gets an id. A safe incoming `X-Request-ID` (letters, digits, `.`, `_`, `-`, up to 128 characters, for example from a proxy) is reused; otherwise one is generated. It is returned in the `X-Request-ID` response header and attached to every line logged while handling the request, including one access line with the method, path, status and duration. Query strings are never logged.

### API keys

Scripts and CI jobs can call the API with a personal API key instead of a password. Create one on the **API keys** page or with `POST /api/v1/api-keys` (`name`, optional `expires_in_days` from 1 to 365), then send it like a login token:

```bash
curl -H "Authorization: Bearer snt_..." http://localhost:8000/api/v1/findings
```

A key acts as the user who created it, with that user's current role; deactivating the user disables their keys. The key is shown once, at creation: Sentinel stores only its SHA-256 hash and its first 12 characters, to tell keys apart. Revoking a key (`DELETE /api/v1/api-keys/{id}`) stops it immediately. Keys cannot create, list or revoke keys: that needs a normal sign-in, so a leaked key cannot outlive its revocation. Each user can have up to 25 keys.

### Settings

The **Settings** page shows your account and lets you change your password (`POST /api/v1/auth/me/password` with `current_password` and `new_password`). The response carries a new login token; tokens issued before the change stop working, so other signed-in sessions end. Personal API keys keep working; revoke them separately. Wrong current passwords count towards the [login throttle](#api-hardening), and an API key cannot change a password.

Admins also see the server's configuration (`GET /api/v1/settings`), grouped by area: the values the API is running with, named by environment variable. It is read-only: change the environment and restart. Every value is listed explicitly, secrets appear only as set or not set, and the database URL is shown without its password.

### Finding trends

The dashboard's **Trends** panel shows, for the last 7, 30 or 90 days, how many findings were open at the end of each day and how many were opened and resolved each day, with a table view of the same numbers. The API is `GET /api/v1/findings/trends?days=30` (7 to 365, optional `target_id`): one entry per UTC day with `opened`, `resolved` (moved to remediated or false positive), `reopened` and `open`. Daily open counts are worked out backwards from today's count and the findings' status history, so trends need no extra storage and cover data recorded before this feature.

### Exporting findings

**Export CSV** on the Findings page downloads every finding that matches the current filters, not just the page on screen. The API is `GET /api/v1/findings/export`, which takes the same filters as `GET /api/v1/findings` (`severity`, `status`, `source`, `repository`, `owner`, `q`). Columns: id, severity, status, risk score, confidence, secret type, source, repository, file path, line, owner, verification status, created and updated times. Secret values are never included.

Values that a spreadsheet would run as a formula (starting with `=`, `+`, `-`, `@`, tab or carriage return) are prefixed with `'`, because repository names and paths come from the scanned repositories. One export holds at most 100,000 findings, newest first; the `X-Truncated: true` header (and a note on the page) says when the limit was reached.

### Webhooks

Admins can have Sentinel notify other systems (chat, ticketing, CI) when a scan finishes. Add a webhook on the **Webhooks** page or with `POST /api/v1/webhooks` (`name`, `url`, `events`: `scan.completed` and/or `scan.failed`). Each delivery is a JSON `POST`:

```json
{"event": "scan.completed", "delivery_id": "…", "sent_at": "…",
 "scan": {"id": "…", "target_id": "payments-service", "status": "completed",
          "finding_count": 3, "error": null, "created_at": "…", "started_at": "…", "finished_at": "…"}}
```

Payloads never contain secret values or finding details. Every request carries `X-Sentinel-Event`, `X-Sentinel-Delivery`, `X-Sentinel-Timestamp` (Unix seconds) and `X-Sentinel-Signature: sha256=<hex>`, an HMAC-SHA256 of `<timestamp>.<raw body>` keyed with the webhook's secret. The secret is shown once, when the webhook is created. Receivers should recompute the signature, compare it in constant time, and reject old timestamps:

```python
expected = (
    "sha256="
    + hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
)
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Because the server makes these requests, a webhook cannot point inside your network: URLs must use HTTPS, the host is resolved before each delivery, local and private addresses are refused, and the request goes to the checked address (with TLS verified against the host name) so DNS cannot change in between. Redirects are not followed and deliveries time out after `WEBHOOK_TIMEOUT_SECONDS` (5). For local development only, `WEBHOOK_ALLOW_PRIVATE_HOSTS=true` allows private hosts and plain HTTP.

Deliveries run after the scan is recorded and never change its outcome. Each webhook shows its last delivery's time and status code or error; **Send test** delivers a `ping` event. Failed deliveries are not retried.

### GitHub, GitLab and Bitbucket integration

Sentinel can scan every push and pull request (merge request) and report the result on the commit, where the platform shows it next to the pull request and can require it before merging (GitHub branch protection, GitLab and Bitbucket merge checks).

1. Register the repository as a target with its HTTPS URL (for example `https://github.com/acme/app.git`).
2. Set the webhook secret, and a token that may write commit statuses, for the platform:

   | Platform | Secret | Token |
   |---|---|---|
   | GitHub | `GITHUB_WEBHOOK_SECRET` | `GITHUB_TOKEN`: fine-grained token with *Commit statuses: write* |
   | GitLab | `GITLAB_WEBHOOK_SECRET` | `GITLAB_TOKEN`: project access token with the `api` scope |
   | Bitbucket | `BITBUCKET_WEBHOOK_SECRET` | `BITBUCKET_TOKEN`: repository access token with *Repositories: read* |

3. Add a webhook on the platform pointing to `https://<sentinel>/api/v1/integrations/{github|gitlab|bitbucket}/events`, with the same secret, for push and pull request (merge request) events. GitHub and Bitbucket sign each call with it (HMAC-SHA256); GitLab sends it as `X-Gitlab-Token`.

Each push to a branch, and each opened or updated pull request, starts a scan of that branch. The commit gets a `sentinel/secrets` status: pending while the scan runs, then **failure** if the scan found open secrets at or above `PLATFORM_CHECK_FAIL_ON` (default `high`), **success** otherwise, or **error** if the scan failed. With `PUBLIC_URL` set (for example `https://sentinel.example.com`), the status links to the scan. The scan page shows which push or pull request started it and whether the platform accepted the status.

Calls without the right signature are refused (401); a platform without a secret answers 404. Pushes of tags, deleted branches, and pull requests from forks are ignored, as are repositories that are not registered targets. A branch scan does not verify remediations, since other branches may still differ. Only github.com, gitlab.com and bitbucket.org are supported; self-hosted instances are not yet. Any scan can also target a branch with `options.branch` in `POST /api/v1/scans` (remote targets only).

### Kubernetes clusters

With `KUBERNETES_ENABLED=true`, admins can register clusters as targets (provider **Kubernetes cluster** on the Targets page) and scan them like repositories.

- **Connection**: a target names a context of the kubeconfig on the Sentinel server (`KUBECONFIG`, default `~/.kube/config`), or `in-cluster` for the service account Sentinel runs as. Its URL is `kubernetes://<context>`, optionally with `?namespaces=payments,web`; without namespaces, every namespace the context may list is scanned. Credentials stay in the kubeconfig: the database holds only context names. **Check connection** on the Targets page (`POST /api/v1/kubernetes/targets/{id}/check`) shows the server version and the namespaces a scan covers, and `GET /api/v1/kubernetes/contexts` lists the context names (never servers or credentials).
- **What a scan reports**:
  - credentials in **ConfigMap** data, where anyone who may read ConfigMaps can see them;
  - literal credentials in the **env** of Deployments, StatefulSets, DaemonSets, Jobs, CronJobs and bare Pods (`valueFrom` a Secret is fine and not reported);
  - **Secret values copied into annotations**, mostly kubectl's `last-applied-configuration`, which `kubectl get -o yaml` shows to anyone who may read the object; other annotations are scanned too;
  - **stale Secrets**: Secret data unchanged for `KUBERNETES_SECRET_MAX_AGE_DAYS` (default 90), one finding per key. They carry half confidence, since the value is stored correctly and only needs rotating. Service account tokens and Helm release records are skipped.
- ConfigMaps, env values and annotations are scanned with Gitleaks (built-in and custom rules) from a private temporary directory. Secret values are only held in memory, to fingerprint them: a cluster Secret shows up under **Same secret elsewhere** when the same value leaked in Git. Sentinel only gets and lists; it never changes the cluster. Without permission to list Secrets, the rest is still scanned.
- Findings have source `kubernetes` and locations such as `k8s/payments/configmap/app-config/data/DB_PASSWORD` or `k8s-secrets/payments/api-keys/token`. Findings in live cluster objects get the resource-impact risk factor.

The read-only RBAC a scan needs is in `deploy/kubernetes/components/cluster-scanning` (get/list on namespaces, ConfigMaps, Secrets, Pods and workloads). Add that kustomize component to an overlay to scan the cluster Sentinel runs in.

### Governance

The **Governance** page measures open findings from every source (Git, Kubernetes and, later, cloud and CI/CD) against policies that admins define, and lists what falls short:

| Rule | Violated by |
|---|---|
| Remediation deadline (`remediation_sla`) | open findings of a severity or above, older than N days |
| Ownership required (`ownership_required`) | open findings without an owner, older than N days |
| No live credentials (`no_active_credentials`) | open findings whose provider still accepts the credential ([secret validation](#secret-validation)) |
| No reused secrets (`no_reused_credentials`) | one secret value open in more than one source (for example a Kubernetes Secret whose value also leaked in Git), or in more than one target |

A policy can be limited to some sources. For each enabled policy, the report shows whether it is met, the violations per source, and up to 20 violating findings, oldest first. **Add recommended policies** adds five sensible defaults. Anyone who may read findings sees the report (`GET /api/v1/governance/report`); admins manage policies (`/api/v1/governance/policies`, permission `governance:manage`). Evaluation runs on demand, read-only, from the findings in the database.

### AI-assisted analysis

With `AI_ANALYSIS_ENABLED=true`, analysts and admins can click **Analyze with AI** on a finding to have Claude assess it: whether it is likely a real credential or a false positive, how urgent it is, why, and ordered steps to fix it. The answer is advice: it is stored and shown on the finding page (`GET /api/v1/findings/{id}/ai-analysis`), and never changes the finding's status, owner or score.

- **What is sent**: only the finding's metadata: secret type, source, repository, path and line, file context, whether it is in the current code, commit date, confidence, risk and severity, liveness, verification state, whether it has an owner, and how many other places hold the same value. Never the secret value (Sentinel does not store it), remediation notes, owner names or commit authors.
- **Cost**: it uses Anthropic's pay-as-you-go API, billed per token to your Anthropic account. Each click is one request; nothing runs automatically, and `AI_ANALYSIS_DAILY_LIMIT` (default 100) caps requests per day across the server. Each stored analysis records its token counts.
- **Setup**: set `ANTHROPIC_API_KEY` on the server (on a development machine, `ant auth login` works instead). `AI_MODEL` defaults to `claude-opus-5-5`. If the model declines a request for safety reasons, the API retries it on a suitable fallback model in the same call.

`POST /api/v1/findings/{id}/ai-analysis` (permission `findings:triage`) requests an analysis; `GET /api/v1/findings/ai-analysis/status` says whether the feature is on.

### Plugins

Installed Python packages can add scanners and scan notifiers through the `sentinel.scanners` and `sentinel.notifiers` entry points. A plugin runs inside the API, so it loads only when its name is listed in `PLUGINS` (for example `PLUGINS=dotenv,log-summary`). Scanner plugins are chosen by name when starting a scan (`"scanners": ["git", "dotenv"]`), and their results go through the same analysis, scoring and persistence as built-in ones. The Settings page and `GET /api/v1/plugins` show what loaded and why anything failed. See [docs/plugins.md](docs/plugins.md) for the contract and `plugins/sentinel-plugin-example` for a working example.

### Python SDK

`sdk/` is a Python package (`sentinel-sdk`, needs `httpx`) for scripts and services that work with Sentinel: targets, scans (start, wait, cancel), findings (filter, iterate every page, triage, notes, related occurrences, CSV export) and the governance report, with typed errors. Install it with `pip install ./sdk` and use an API key:

```python
from sentinel_sdk import SentinelClient

with SentinelClient.from_env() as sentinel:  # SENTINEL_URL, SENTINEL_TOKEN
    scan = sentinel.scans.wait(sentinel.scans.start("payments-service").id)
    for finding in sentinel.findings.iter(repository="payments-service", status="discovered"):
        print(finding.severity, finding.location)
```

See [sdk/README.md](sdk/README.md). For other languages, generate a client from `/openapi.json`.

### Command-line client

`cli/sentinel.py` is a single file that needs only Python 3.11+ and its standard library, so a CI job can copy it and run it. It reads `SENTINEL_URL` and `SENTINEL_TOKEN` (use an API key; a token on the command line is visible to other processes):

```bash
export SENTINEL_URL=https://sentinel.example.com
export SENTINEL_TOKEN=snt_...
python cli/sentinel.py scan payments-service --fail-on high   # start, wait, gate
python cli/sentinel.py findings --severity critical --target payments-service
python cli/sentinel.py targets
python cli/sentinel.py whoami
```

`scan` starts a scan of a registered target and waits for it (`--timeout`, default 30 minutes; `--no-wait` prints the scan id instead). It then counts the target's open (discovered or confirmed) findings at or above `--fail-on` (`low`, `medium`, `high` (default), `critical` or `none`). Add `--json` before the command for machine-readable output. Exit codes: `0` success, `1` open findings at or above the threshold, `2` the scan failed, was cancelled or timed out, `3` a usage, configuration or API error. The client refuses to send the token over plain `http` except to `localhost`.

Ready-made integrations for GitHub Actions, GitLab CI and Jenkins wrap this client; see [integrations/README.md](integrations/README.md).

### Scanning remote repositories

A target whose URL is a remote Git URL is cloned for each scan (`--no-checkout`, so no files are written out) into a temporary directory under `SCAN_WORK_DIR` (default: the system temp directory), scanned, and deleted. The clone counts against the scan timeout (`SCAN_TIMEOUT_SECONDS`) and is stopped when it grows past `SCAN_REMOTE_MAX_SIZE_MB`.

Which URLs are accepted, both when a target is registered (422 on the `url` field) and again at scan time:

| Setting | Default | Meaning |
|---|---|---|
| `SCAN_REMOTE_ALLOWED_SCHEMES` | `https` | Comma-separated. Add `ssh` only if the backend has SSH keys and known hosts set up; `http` and `git` are unencrypted |
| `SCAN_REMOTE_ALLOWED_HOSTS` | `github.com,gitlab.com,bitbucket.org` | Comma-separated host names; `*` allows any public host |
| `SCAN_REMOTE_ALLOW_PRIVATE_HOSTS` | `false` | Allow private and local addresses (an internal Git server). Off, Sentinel refuses loopback, private, link-local and metadata addresses, local names such as `localhost` or `*.internal`, and host names that resolve to any of them |
| `SCAN_REMOTE_MAX_SIZE_MB` | `500` | Largest clone allowed |
| `SCAN_REMOTE_TOKEN` | unset | Token for private repositories. Sent only over HTTPS, only to `SCAN_REMOTE_TOKEN_HOSTS`, as an HTTP header passed to git through its environment. Never stored on targets, written to logs or returned by the API |
| `SCAN_REMOTE_TOKEN_HOSTS` | `github.com` | Hosts that receive the token |

URLs with embedded credentials, `file://` URLs, query strings and fragments are always rejected. Clones only use the URL's own transport (no redirects, no `file://` or other protocols through submodules), connect to the addresses the policy checked, and ignore the host's global git configuration.

### Backend setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Configure the required environment variables and database connection according to the backend configuration before running the application.

Create the first admin account (prompts for a password). Anyone else can create an account from the sign-in page (`/register`); self-registered accounts are read-only viewers until an admin promotes them. Set `SELF_REGISTRATION_ENABLED=false` to allow only admin-created accounts:

```bash
uv run python -m backend.scripts.manage_users create admin@example.com --role admin
```

For demo data (users, targets, scans and findings), run `uv run python -m backend.scripts.seed_dev_data`. Add `--password-stdin` to choose the demo users' password.

### Running the tests

The backend tests run against a separate PostgreSQL database, `sentinel_test`, never the
development database `sentinel` that the Docker Compose backend uses. Start PostgreSQL and run
the suite:

```bash
docker compose up -d db
uv run python -m pytest
```

- The test database is created automatically on the first run, on the same server as the
  development database (`localhost:5433`). Tests that need PostgreSQL build the schema before
  each test and drop it afterwards; the development database is never touched.
- Set `TEST_DATABASE_URL` to use another database. Its name must contain `test` as a word
  (for example `sentinel_test` or `test_sentinel`), and it must differ from `DATABASE_URL`;
  otherwise the suite stops before touching anything.
- Most tests use in-memory SQLite and run without PostgreSQL. Without a reachable server,
  only the PostgreSQL tests fail, with a message saying how to start it.

### Frontend setup

```bash
cd frontend
npm install
```

Use the frontend scripts defined in `frontend/package.json` to start the development server.

> Note: Application startup commands and environment requirements may evolve as development progresses. Check the backend and frontend configuration files for the current commands.

---

## Documentation

Project documentation is maintained in the `docs/` directory.

| Document | Description |
|---|---|
| `architecture.md` | System architecture |
| `roadmap.md` | Development roadmap |
| `tasks.md` | Implementation progress checklist |
| `risk-scoring.md` | Risk scoring approach |
| `evaluation.md` | Detection quality: method, metrics and results (`uv run python -m backend.scripts.evaluate_detection`) |

---

## Known Limitations

Sentinel is under active development.

- The current implementation focuses on the backend foundation and Git scanning workflow.
- Not all planned scanning integrations are available.
- AWS, Kubernetes, and other cloud integrations remain planned work.
- Advanced AI-assisted analysis and governance capabilities are not yet complete.
- Frontend development is ongoing.
- Production deployment capabilities should not be assumed to be complete.

Check the open GitHub issues and project roadmap for current development status.

---

## Contributing

Contributions are welcome!

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

Development follows an issue-driven workflow. Choose an issue, check its dependencies, create a dedicated branch, implement and test your changes, and submit a pull request for review.

For security-related issues, please refer to [SECURITY.md](SECURITY.md).

---

## License

Sentinel is licensed under the [Apache License 2.0](LICENSE).