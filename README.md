# Sentinel

> An AI-assisted, cloud-native secret discovery, governance, and lifecycle management platform.

**Live site: <https://sentinel-qz0j.onrender.com>** (free hosting: after a quiet spell the first page takes about a minute; accounts are created by its administrator)

[![The welcome page of Sentinel: Finds leaks, proves fixes](docs/images/welcome.jpeg)](https://sentinel-qz0j.onrender.com)

Sentinel is an open-source security platform that discovers exposed secrets in Git repositories, Kubernetes clusters and AWS accounts, works out how risky each one is and who owns it, and tracks it until it is fixed. A FastAPI backend with PostgreSQL does the scanning and analysis; a React dashboard, a REST API, a command-line client and a Python SDK sit on top.

## Table of Contents

- [A Quick Tour](#a-quick-tour)
- [Try the Demo](#try-the-demo)
- [Current Capabilities](#current-capabilities)
- [Not Yet Implemented](#not-yet-implemented)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Getting Started](#getting-started)
- [Documentation](#documentation)
- [Known Limitations](#known-limitations)
- [Contributing](#contributing)
- [License](#license)

---

## A Quick Tour

How a leaked password goes from found to proven gone. The data in the pictures is made up.

### 1. Log in

![The login page, with an email and a password entered](docs/images/sign-in.jpeg)

Choose **Personal** or **Team**. A personal account is yours alone. In a team, everyone sees the same data and has a role: viewers look, analysts start scans and work on findings, admins manage everything but people, and the owner also invites teammates and sets their roles. No account ever sees another one's data ([Accounts and teams](#accounts-and-teams)). After five wrong passwords an account has to wait before the next try.

### 2. See where you stand

![The dashboard after signing in: open findings over time, the most urgent ones, and a ring by severity](docs/images/dashboard.jpeg)

The dashboard answers two questions. The green chart shows whether the number of open findings is growing or shrinking, and **Needs attention** lists what to fix first, by risk score.

### 3. Go through the findings

![The list of findings with severity, risk score, location and status](docs/images/findings.jpeg)

Each row is one secret in one place, with the exact file and line. Filter by severity, status or target, search by path or owner, or export the list as CSV. The secret itself is never stored or shown.

### 4. Fix one

![A critical finding: its progress from found to proven gone, its risk score, and how to fix it](docs/images/finding.jpeg)

A finding shows how risky it is, from 0 to 100, and the steps to fix that kind of secret. The bar at the top follows it from **Found** to **Proven gone**, which it reaches only when a later scan no longer finds the secret.

### 5. Keep to your rules

![Governance: one of five policies met, with the findings that break the others](docs/images/governance.jpeg)

Policies set the rules, for example that every finding has an owner within 2 days, or that high ones are fixed within 7. Sentinel lists the findings that break each one, across Git, Kubernetes and AWS.

---

## Try the Demo

The demo runs on your own computer with made-up data, and needs no backend or database:

```bash
git clone https://github.com/vxrdhxn/Sentinel.git
cd Sentinel/frontend
npm install
npm run dev:mock
```

Open the address it prints and sign in with one of these accounts. They exist only in the demo, not on the live site:

| Account | Email | Password | Can |
|---|---|---|---|
| Team, owner | `admin@sentinel.dev` | `sentinel-admin` | do everything, and manage the team |
| Team, analyst | `analyst@sentinel.dev` | `sentinel-analyst` | start scans and work on findings |
| Team, viewer | `viewer@sentinel.dev` | `sentinel-viewer` | look at everything |
| Personal | `personal@sentinel.dev` | `sentinel-personal` | do everything, alone |

The demo keeps one set of data for all four; a real server keeps every account's data apart.

---

## Current Capabilities

Each item links to its section under [Getting Started](#getting-started).

### Discovery
- **Git repositories**: local checkouts and remote repositories by URL (GitHub, GitLab, Bitbucket or any Git host), current tree or full history, any branch ([remote scans](#scanning-remote-repositories))
- **Kubernetes clusters**: credentials in ConfigMaps, literal credentials in workload env, Secret values leaked into annotations, and stale Secrets ([Kubernetes](#kubernetes-clusters))
- **AWS accounts**: root, stale and unused IAM access keys, Secrets Manager secrets that are not rotated, and credentials in S3 objects ([AWS](#aws-accounts))
- **Detection**: Gitleaks rules plus [custom rules](#custom-detection-rules), with confidence scoring that discounts placeholders, samples and test fixtures, and a measured precision/recall ([docs/evaluation.md](docs/evaluation.md))
- **[Secret validation](#secret-validation)**: optional checks of whether GitHub, GitLab and Slack tokens are still live
- **[Plugins](#plugins)**: extra scanners and notifiers from installed Python packages

### Analysis
- **Risk scoring** by secret type, confidence, exposure, source and resource impact ([docs/risk-scoring.md](docs/risk-scoring.md))
- **[Context analysis](#context-analysis)**: file type, whether the secret is still in the current code, the commit that introduced it, and the same secret found elsewhere (across files, repositories and clusters)
- **[Exposure analysis](#exposure-analysis)**: public repositories detected automatically
- **Ownership** from [CODEOWNERS](#finding-owners-from-codeowners), and remediation guidance per secret type
- **[AI-assisted analysis](#ai-assisted-analysis)** (optional): Claude or an open model on Groq assesses a finding on request, from its metadata only

### Governance and lifecycle
- **Finding lifecycle**: discovered, confirmed, false positive, remediated, with an audit trail, owners and notes
- **Remediation verification**: rescans confirm fixes and reopen regressions
- **[Governance](#governance) policies** across all sources: remediation deadlines, ownership, no live credentials, no reused secrets
- **[Trends](#finding-trends)** over time and **[CSV export](#exporting-findings)**

### Integrations
- **[GitHub, GitLab and Bitbucket](#github-gitlab-and-bitbucket-integration)**: pushes and pull requests trigger scans, with the result reported as a commit status
- **[Webhooks](#webhooks)** for finished scans, and a **[command-line client](#command-line-client)** with a CI gate (ready-made GitHub Actions, GitLab CI and Jenkins integrations in `integrations/`)
- **[Python SDK](#python-sdk)** and a documented REST API (OpenAPI at `/docs`)

### Platform
- **Welcome page** (`/welcome`): what Sentinel does, for visitors who are not signed in
- **Dashboard**: findings, scans, targets, governance, rules, API keys, webhooks and [settings](#settings)
- **[Personal and team accounts](#accounts-and-teams)**: separate data for every person and every team, with invitations and admin, analyst and viewer roles
- **Access control**: [personal API keys](#api-keys), self-registration (optional)
- **Hardening**: [login throttling, security headers, CORS](#api-hardening), and [production settings](#production-settings) that refuse insecure defaults
- **Observability**: structured JSON [logging](#logging), Prometheus [metrics](#metrics), OpenTelemetry [tracing](#tracing)
- **Deployment**: Docker Compose, Kubernetes manifests, and one container on Render with a Neon database, which is how the live site runs ([docs/deployment.md](docs/deployment.md))

---

## Not Yet Implemented

- **Other clouds**: only AWS is supported; Azure and Google Cloud are not.

See [docs/roadmap.md](docs/roadmap.md) and [docs/tasks.md](docs/tasks.md) for the full checklist.

---

## Architecture

1. **Targets** (Git repositories, Kubernetes clusters or AWS accounts) are registered.
2. A **scan** runs the selected scanners: Gitleaks over a checkout, cluster objects or S3 objects, checks of AWS access keys and secrets, plus any scanner plugins. Scans start from the dashboard, the API, the CLI or a Git platform webhook.
3. Detections are **normalized** and enriched by **context and exposure analysis**.
4. Each finding gets a **risk score**, a **severity** and a suggested **owner**.
5. Findings are **persisted** and reconciled with earlier scans (remediation verification).
6. **Notifications** go out: webhooks, Git platform commit statuses, notifier plugins.
7. The **REST API** serves the dashboard, the CLI and the SDK; the frontend's types are generated from its OpenAPI document.

See [docs/architecture.md](docs/architecture.md) for the details.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL |
| Scanning | Gitleaks, Git, the Kubernetes Python client, the AWS SDK (boto3) |
| Frontend | React, TypeScript, Vite, TanStack Query, Tailwind CSS |
| API specification | OpenAPI (generated TypeScript types) |
| AI (optional) | Claude (Anthropic API) or open models (Groq API) |
| Observability | Prometheus, OpenTelemetry |
| Deployment | Docker, Docker Compose, Kubernetes (kustomize), Render, Neon |
| CI | GitHub Actions |

---

## Getting Started

### Prerequisites

- Git
- Docker with Compose (runs everything, or only PostgreSQL for development)
- [uv](https://docs.astral.sh/uv/) for backend development; it installs Python 3.13 if needed
- Node.js 22.12 or later and npm, for frontend development
- Gitleaks 8.30.1 on the `PATH`, to scan or run all tests outside Docker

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

For production, use `docker-compose.prod.yml`, the Kubernetes manifests in `deploy/kubernetes`, or Render and Neon; see [docs/deployment.md](docs/deployment.md).

Create the first admin inside the container, then sign in at <http://localhost:8080>:

```bash
docker compose exec backend python -m backend.scripts.manage_users create admin@example.com --role admin
```

Or fill the database with demo data instead: three users (`admin@example.com`, `analyst@example.com` and `viewer@example.com`, password `sentinel-dev-password`), three targets, their scans and triaged findings. It creates only what is missing and refuses to run with `ENVIRONMENT=production`:

```bash
docker compose exec backend python -m backend.scripts.seed_dev_data
```

`scripts/container-smoke-test.sh` checks the running stack end to end: it creates a throwaway repository with a synthetic key, scans it through the API and verifies the finding, then loads the app from the frontend and signs in and lists findings through its `/api` proxy. CI builds both images and runs the same check.

### Accounts and teams

Everything in Sentinel belongs to a *workspace*, and nobody can see into another one: its targets, scans, findings, rules, policies and webhooks do not exist for them (`404`).

- **Personal account**: a workspace of one. You can do everything in it, and nobody can be invited.
- **Team account**: whoever signs up names the team and owns it. On the **Team** page the owner invites people, changes their roles and removes them. The owner cannot be removed or demoted.

| In a team | Viewer | Analyst | Admin | Owner |
|---|:-:|:-:|:-:|:-:|
| See targets, scans and findings; create API keys | ✓ | ✓ | ✓ | ✓ |
| Start scans, triage findings | | ✓ | ✓ | ✓ |
| Manage targets, rules, policies and webhooks | | | ✓ | ✓ |
| Invite and remove people, change roles | | | | ✓ |

- **Invitations** are links that the owner sends themselves; Sentinel sends no email. A link is for one email address and one role, works once and for 7 days, also when `SELF_REGISTRATION_ENABLED=false`.
- **One email address is one account**, personal or team. Use another address to have both.
- **The server's own access** (AWS and Kubernetes credentials, folders on the server, `SCAN_REMOTE_TOKEN`, scans from GitHub, GitLab and Bitbucket events, plugins and the server's settings) belongs to one workspace: that of the first admin made with `manage_users create`. Every other account can scan public repositories by URL.
- **Fair use**: every other workspace may have `MAX_CONCURRENT_SCANS_PER_WORKSPACE` unfinished scans (default 1) and `AI_ANALYSIS_WORKSPACE_DAILY_LIMIT` AI analyses a day (default 20).

From the command line, `make-team EMAIL NAME` turns someone's personal account into a team, `create` adds people to the server's workspace (once it is a team), and `grant-server EMAIL` moves the server's access to their workspace.

When an older database is upgraded, all its data goes to the oldest admin's workspace, and every other account starts with an empty personal one.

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

### AWS accounts

With `AWS_ENABLED=true`, admins can register AWS accounts as targets (provider **AWS account** on the Targets page) and scan them like repositories.

- **Connection**: a target names a profile of the AWS configuration on the Sentinel server (`~/.aws`), or `default` for the standard credential chain: environment variables, the default profile, or the role of the instance, task or pod Sentinel runs as. Its URL is `aws://<profile>`, optionally with `?regions=us-east-1,eu-west-1` (for Secrets Manager; default: the profile's region) and `&buckets=a,b` (default: every bucket). Credentials stay in the AWS configuration: the database holds only profile names. **Check connection** (`POST /api/v1/aws/targets/{id}/check`) shows the account, the identity used and which services it may read.
- **Permissions**: attach `deploy/aws/sentinel-scanner-policy.json` to a user or role made for Sentinel. It only lists and reads, and cannot read secret values. Do not use the root user.
- **What a scan reports**:
  - **IAM access keys**: any key of the root user, and active keys older than `AWS_ACCESS_KEY_MAX_AGE_DAYS` (default 90), as unused when they were not used for as long. Key IDs are fingerprinted, so an IAM key shows up under **Same secret elsewhere** when it leaked in Git;
  - **Secrets Manager**: secrets not changed for `AWS_SECRET_MAX_AGE_DAYS` (default 90), and credentials typed into descriptions or tags. AWS counts any edit of a secret, tags included, as a change. Secrets managed by another AWS service are skipped. With `AWS_READ_SECRET_VALUES=true` (and `secretsmanager:GetSecretValue`), stale values are fingerprinted in memory to link them to leaks;
  - **S3**: credentials in text objects (configuration, code, dumps, Terraform state...) up to `AWS_S3_MAX_OBJECT_KB` (default 512), at most `AWS_S3_MAX_OBJECTS` per bucket (default 500). Findings in buckets that a policy or ACL makes public are scored as public. S3 requests and downloads are billed to the account.
- A service the credentials may not read is skipped, and the rest is still scanned. Such a scan, or one that reaches the object limit, does not verify remediations, since what it did not see may still be there.
- Findings have source `cloud` and locations such as `aws-iam/user/ci/stale-access-key/W5FD`, `aws-secrets/us-east-1/prod/db` or `s3/app-config/prod/app.env`.

With Docker Compose, add `docker-compose.aws.yml` to mount an AWS configuration read-only. Use a directory with only the scanner's profile (`config` and `credentials` files), not your own `~/.aws`, whose logins the container could then use: `SENTINEL_AWS_DIR=$HOME/.aws-sentinel docker compose -f docker-compose.yml -f docker-compose.aws.yml up -d`.

### Governance

The **Governance** page measures open findings from every source (Git, Kubernetes, AWS and, later, CI/CD) against policies that admins define, and lists what falls short:

| Rule | Violated by |
|---|---|
| Remediation deadline (`remediation_sla`) | open findings of a severity or above, older than N days |
| Ownership required (`ownership_required`) | open findings without an owner, older than N days |
| No live credentials (`no_active_credentials`) | open findings whose provider still accepts the credential ([secret validation](#secret-validation)) |
| No reused secrets (`no_reused_credentials`) | one secret value open in more than one source (for example a Kubernetes Secret whose value also leaked in Git), or in more than one target |

A policy can be limited to some sources. For each enabled policy, the report shows whether it is met, the violations per source, and up to 20 violating findings, oldest first. **Add recommended policies** adds five sensible defaults. Anyone who may read findings sees the report (`GET /api/v1/governance/report`); admins manage policies (`/api/v1/governance/policies`, permission `governance:manage`). Evaluation runs on demand, read-only, from the findings in the database.

### AI-assisted analysis

With `AI_ANALYSIS_ENABLED=true`, analysts and admins can click **Analyze with AI** on a finding to have a language model assess it: whether it is likely a real credential or a false positive, how urgent it is, why, and ordered steps to fix it. The answer is advice: it is stored and shown on the finding page (`GET /api/v1/findings/{id}/ai-analysis`), and never changes the finding's status, owner or score.

- **What is sent**: only the finding's metadata: secret type, source, repository, path and line, file context, whether it is in the current code, commit date, confidence, risk and severity, liveness, verification state, whether it has an owner, and how many other places hold the same value. Never the secret value (Sentinel does not store it), remediation notes, owner names or commit authors.
- **Providers**: `AI_PROVIDER` chooses who is asked. `anthropic` (default) is Claude, pay-as-you-go, billed per token to your Anthropic account. `groq` serves open models and has a [free plan](https://console.groq.com/docs/rate-limits) with daily limits. The metadata goes to the chosen provider; the finding page names it.
- **Limits**: each click is one request; nothing runs automatically, and `AI_ANALYSIS_DAILY_LIMIT` (default 100) caps requests per day across the server. Each stored analysis records its token counts.
- **Setup with Groq**: set `AI_PROVIDER=groq` and `GROQ_API_KEY` (create one at [console.groq.com/keys](https://console.groq.com/keys)). `GROQ_MODEL` defaults to `openai/gpt-oss-120b`; another model must support strict JSON schema output. Consider turning on Zero Data Retention in Groq's Data Controls.
- **Setup with Claude**: set `ANTHROPIC_API_KEY` on the server (on a development machine, `ant auth login` works instead). `AI_MODEL` defaults to `claude-opus-5-5`. If the model declines a request for safety reasons, the API retries it on a suitable fallback model in the same call.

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

From the root of the repository, install the dependencies, start PostgreSQL, create the tables and start the API on <http://localhost:8000>:

```bash
uv sync --all-extras --dev
docker compose up -d db
uv run python -m alembic upgrade head
uv run python -m uvicorn backend.app.main:app --reload
```

The defaults work for development. To change a setting, copy `.env.example` to `.env` and edit it.

Create the first admin account (prompts for a password). Anyone else can create an account on the sign-up page (`/register`); each gets a workspace of its own and sees nothing of yours. Set `SELF_REGISTRATION_ENABLED=false` to allow only invited accounts and those made on the command line:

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

Then start the development server, either against the API or with made-up data and no backend:

```bash
npm run dev
npm run dev:mock
```

See [frontend/README.md](frontend/README.md) for the settings, the design system and the tests.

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
| `deployment.md` | Production deployment with Compose, Kubernetes, or Render and Neon |
| `plugins.md` | The scanner and notifier plugin contract |
| `implementation-notes/` | Design notes for individual features |

---

## Known Limitations

- **One API process.** Scans run as in-process background tasks, so deploy a single API replica; a restart fails scans that were running. Login throttling counts are kept in memory too.
- **AWS scans cover IAM access keys, Secrets Manager and S3** only; Lambda, ECS, EC2 user data and Parameter Store are not read. Old S3 object versions are not either.
- **Git platform integrations cover github.com, gitlab.com and bitbucket.org only**, not self-hosted instances, and pull requests from forks are not scanned.
- **Scans run on demand or from webhooks**; there is no built-in schedule (use the CLI from a scheduler or CI).
- **Kubernetes scans read clusters through the server's kubeconfig or service account**; plugins load at startup, so restart the API after installing or enabling one.
- **The Kubernetes and Git platform integrations are tested against simulated APIs**; validate them against your own cluster and repositories before relying on them.

---

## Contributing

Contributions are welcome!

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

Development follows an issue-driven workflow. Choose an issue, check its dependencies, create a dedicated branch, implement and test your changes, and submit a pull request for review.

For security-related issues, please refer to [SECURITY.md](SECURITY.md).

---

## License

Sentinel is licensed under the [Apache License 2.0](LICENSE).