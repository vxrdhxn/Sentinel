# #101 Scan remote Git repositories by URL

## Acceptance criteria

- [x] A public HTTPS repository can be registered and scanned end to end: checked against
  `https://github.com/octocat/Hello-World.git` locally and inside the backend container (see
  Verification). CI uses a local Git server instead (no network).
- [x] Unsafe URLs are rejected with a clear validation error: 422 on `url` at registration
  (`loc: ["body", "url"]`, so the frontend shows it on the field), and again when a scan is
  started
- [x] Temporary clones are always cleaned up: after success, scanner failure, clone failure,
  size limit and timeout (tests check the work directory is empty)
- [x] Tokens never appear in logs, API responses or the database (tests check all three, and
  that the token is not in the git command line)

## Flow

`ScanOrchestrator.run_configured` -> remote target? -> `RemoteRepositoryCloner.clone` (context
manager) -> `GitScanner` on the clone -> clone deleted. Local targets are unchanged and still
limited to `SCAN_ALLOWED_BASE_DIRS`.

## URL policy (`backend/app/scans/remote.py`)

- **Schemes:** `SCAN_REMOTE_ALLOWED_SCHEMES`, default `https`. `ssh` (also scp-like
  `git@host:org/repo`), `http` and `git` only when listed.
- **Hosts:** `SCAN_REMOTE_ALLOWED_HOSTS`, default GitHub, GitLab and Bitbucket; `*` for any
  public host.
- **No local or private networks** unless `SCAN_REMOTE_ALLOW_PRIVATE_HOSTS=true`. That covers
  IP literals that are not globally routable (loopback, RFC 1918, link-local including
  `169.254.169.254`, unique-local IPv6, `0.0.0.0`), local names (`localhost`, `*.local`,
  `*.internal`, `*.lan`, `*.home.arpa`, single-label names), and, at clone time, host names
  that resolve to any such address.
- `file:` URLs, credentials in the URL, queries and fragments: rejected (the last three were
  already refused by `RepositoryTarget`).

The policy runs at registration (`POST /targets`), at scan creation (`check_configuration`)
and before cloning (with DNS). Targets registered before a policy change are refused when
scanned.

## Clone hardening

- `--no-checkout`: no working files are written (no checkout filters or symlinks).
  `--single-branch` unless `scan_history` is set; `--branch` when the target has a default
  branch.
- `protocol.allow=never` plus the URL's own scheme: no `file://`, `ext::` or other transports,
  also not through submodules.
- `http.followRedirects=false`: a server cannot redirect the clone to an internal address.
- `http.curloptResolve`: git connects to the addresses the policy just resolved and checked,
  so a second DNS answer cannot point elsewhere (DNS rebinding).
- The host's git configuration is ignored (`GIT_CONFIG_NOSYSTEM`,
  `GIT_CONFIG_GLOBAL=/dev/null`, inherited `GIT_*` variables dropped); no prompts or credential
  helpers; SSH in batch mode with strict host key checking.
- git's output is discarded: it can echo the URL. Only the exit status is logged.

## Limits

- **Timeout:** `SCAN_TIMEOUT_SECONDS` (existing, #71) applies to the clone, then again to
  Gitleaks.
- **Size:** `SCAN_REMOTE_MAX_SIZE_MB` (default 500). The clone directory is measured while
  git runs; past the limit, git and its helper processes are killed.
- Concurrency stays bounded by `MAX_CONCURRENT_SCANS`.

## Token

`SCAN_REMOTE_TOKEN` (a `SecretStr`) is sent only over HTTPS, only to `SCAN_REMOTE_TOKEN_HOSTS`
(default `github.com`), as `Authorization: Basic x-access-token:<token>`. It reaches git through
`GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_0=http.https://<host>/.extraHeader` in git's environment,
never the command line (visible in process listings) or the URL. It is not stored on targets.

## Cleanup

Clones live in `mkdtemp(prefix="sentinel-clone-", dir=SCAN_WORK_DIR)`. The context manager
deletes the directory in `finally`, after clearing read-only flags on pack files and retrying
briefly (on Windows a killed helper may hold a file for a moment). A timeout or size-limit kill
stops the whole process tree first (`killpg`, or `taskkill /T` on Windows).

## Verification

- `uv run python -m pytest` (Postgres up): 768 passed, 1 skipped. New:
  - `tests/scans/test_remote_policy.py`: schemes, hosts, private IPs and names, DNS answers
    (fake resolver), clone command hardening, token scoping.
  - `tests/scans/test_remote_clone.py`: real git against a local HTTP Git server
    (`tests/git_http.py`): clone without checkout, cleanup on success, scanner failure, clone
    failure, size limit and timeout, redirects not followed, token not sent over HTTP, policy
    refusal before any request; orchestrator integration.
  - `tests/e2e/test_remote_scan.py`: through the API with real Gitleaks: register, scan, finding
    at `.env:1`, clone deleted, token and secret absent from responses, database and logs;
    422 for unsafe URLs at registration.
- Real network (manual): `https://github.com/octocat/Hello-World.git` scanned through the
  orchestrator with default settings, locally (git 2.55) and inside the backend image (git
  2.39.5, uid 10001, `scan_history` on); no clone directories left behind.

## Not covered

- SSH needs keys and known hosts in the backend container; Sentinel does not manage them.
- The token is one value for all token hosts. Per-host tokens can follow if needed.
- Repository size is enforced while cloning, not before: providers' size APIs differ.
