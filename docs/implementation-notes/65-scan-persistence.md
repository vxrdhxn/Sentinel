# #65 Persist scan jobs and executions in PostgreSQL

## Acceptance criteria

- [x] Scans survive an application restart
- [x] Existing scan API tests pass unchanged (`tests/backend/test_scans_api.py` is untouched)
- [x] Store tests run against PostgreSQL
- [x] Migration upgrade/downgrade verified

The API response shapes are unchanged. The only new behavior is a `503 {"detail": "Scan
storage is unavailable"}` when the database cannot be reached. Before this change, the
in-memory store could not fail that way.

## Schema (`e8a4c1f7b2d9`)

| Table / column | Notes |
|---|---|
| `scan_jobs` | `id` (UUID), `target_id` → `repository_targets.id`, `status`, `created_at`; indexes on `target_id`, `status`, `(created_at, id)` |
| `scan_executions` | `id`, `scan_id` → `scan_jobs.id` (unique, `ON DELETE CASCADE`), `status`, `started_at`, `completed_at`, `failed_at`, `finding_count`, `error` |
| `findings.last_scan_id` | Nullable FK → `scan_jobs.id`, indexed |

The migration also **merges the two Alembic heads** on main, `a61f9c2d8e40` (users, #61)
and `d54979955ee1` (finding owner, #62). Both revise `d15e37c9270f`, so `alembic upgrade
head` failed on main before this change.

## Files

| File | Responsibility |
|---|---|
| `backend/app/models/scan.py` | `ScanJobRecord`, `ScanExecutionRecord` |
| `backend/app/models/finding.py` | `last_scan_id` column |
| `backend/app/scans/postgres_store.py` | `PostgresScanStore` (`save`, `get`, `list`, `fail_interrupted`) |
| `backend/app/scans/store.py` | `ScanStoreError`; `InMemoryScanStore` is now used only by tests |
| `backend/app/scans/service.py` | Passes `scan_id` to the `FindingRecorder` |
| `backend/app/findings/persistence.py` | Accepts `scan_id` and writes it to `last_scan_id` |
| `backend/app/api/v1/scans.py` | `get_scan_store` returns `PostgresScanStore(SessionLocal)`; maps `ScanStoreError` to 503 |
| `backend/app/main.py` | `lifespan` runs `recover_interrupted_scans()` on startup |

## Execution flow

1. `POST /scans` → `ScanService.create_scan` → `store.save` (insert, `pending`) → 202.
2. The background task runs `ScanService.execute_scan`, which saves `running`, runs the
   scanners, records findings with `scan_id=job.id`, then saves `completed` or `failed`.
3. `GET /scans` and `GET /scans/{id}` read from PostgreSQL, so their results are the same
   after a restart.
4. On startup, `recover_interrupted_scans` → `PostgresScanStore.fail_interrupted` marks
   every `pending` or `running` scan as `failed` with the error
   `scan interrupted by application restart`. A database error there is logged and does
   not stop the app from starting.

## Design decisions

- **One session per store call** (a `session_factory`, not the request's `get_db`
  session). `execute_scan` runs in a FastAPI background task after the request's
  dependencies have closed their session. This uses the same pattern as
  `SessionFindingRecorder`.
- **Upsert in `save`.** The service saves the whole `ScanRecord` at each transition. The
  store inserts the job and execution on the first save and updates both on later saves.
- **Status is stored on both tables**, because the domain model (`ScanJob.status` and
  `ScanExecution.status`) carries both. History filters use `scan_jobs.status`, which is
  indexed.
- **One execution per job** (unique `scan_id`). Retries would remove that constraint.
- **`pending` scans are also failed on restart**, not only `running` ones (a deviation from
  the issue text). Their background task lives in process memory, so after a restart
  nothing will ever run them.
- **`last_scan_id`, not a scan↔finding join table.** Findings are deduplicated across
  scans (#54), so a finding stores the *most recent* scan that detected it, the same way
  `target_id` is overwritten. A full per-scan detection history would need a join table.
- **List order** is `created_at DESC, id DESC`. The in-memory store broke ties by
  insertion order, which the database does not record, so equal timestamps now fall back
  to the arbitrary but stable `id`.

## Verification

```
uv run python -m ruff check . && uv run python -m ruff format --check .
uv run python -m pytest -q        # 546 passed, 1 skipped; Postgres on localhost:5433
# scratch database sentinel_mig_check:
alembic heads                      # single head e8a4c1f7b2d9
alembic upgrade head               # base → head
alembic check                      # no drift between models and migrations
alembic downgrade a61f9c2d8e40     # scan tables and findings.last_scan_id removed
alembic downgrade base && alembic upgrade head
```

`alembic downgrade -1` is ambiguous at a merge revision. Name the parent instead, as in
the commands above.

Tests:

- `tests/scans/test_postgres_store.py` (PostgreSQL): round trip, update, a new store
  instance, order, filters, pagination, `fail_interrupted`, finding linkage, errors
  mapped to `ScanStoreError`
- `tests/backend/test_scan_persistence_api.py` (PostgreSQL, real wiring): a scan read
  back through a fresh client, startup recovery, 503 mapping
- `tests/scans/test_service.py`: the fake recorder accepts `scan_id`, plus a check that
  the service passes it

## Limitations and follow-ups

- Startup recovery assumes **a single application process**. With several uvicorn
  workers, a worker that starts would fail scans another live worker is running. A real
  job queue or per-worker ownership would fix this.
- If the database is down while a background scan runs, its final state cannot be saved.
  It stays `running` until the next startup.
- `GET /scans` makes two queries per page (a page and a count), as the findings list does.
- No authorization on scan routes yet (#70).

## Concepts to study later

- FastAPI dependency teardown timing versus `BackgroundTasks`
- Alembic merge revisions and branch-aware downgrades
- SQLAlchemy `relationship(lazy="joined")` and why `.unique()` is needed with `scalars()`
- `SELECT … FOR UPDATE` in `fail_interrupted`
