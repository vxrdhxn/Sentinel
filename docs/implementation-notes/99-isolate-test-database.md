# #99 Isolate the test database from the development database

## Problem

Five test modules built an engine from `settings.database_url`, which is the development
database `sentinel` on `localhost:5433`, and ran `Base.metadata.create_all` / `drop_all` on it.
The app's own engine (`backend/app/database.py`) was bound to the same URL, so API tests using the
real `get_db` also wrote there. `drop_all` leaves `alembic_version` behind, so after a test run
Alembic believes the schema is current while every table is gone, and the Compose backend fails
with `relation "findings" does not exist`.

## Acceptance criteria

- [x] Running `pytest` leaves the development database untouched (see Verification)
- [x] The Docker Compose stack keeps working after a test run: the database it uses is no
  longer written by tests
- [x] CI passes: `TEST_DATABASE_URL` points at `sentinel_test` on the service container
- [x] The docs explain the test database setup (README "Running the tests", CONTRIBUTING,
  `.env.example`)

## How it works

- **`TEST_DATABASE_URL`** (setting `test_database_url`, default
  `postgresql+psycopg2://postgres:postgres@localhost:5433/sentinel_test`).
- **Redirect first.** `tests/conftest.py` validates the URL, then sets `settings.database_url`
  and the `DATABASE_URL` environment variable to it before anything imports
  `backend.app.database`. Every engine in the test process, the app's included, uses the test
  database. The `postgres_database` fixture fails if the app engine is bound elsewhere.
- **Guard** (`tests/postgres.py`). The suite stops with a usage error unless the test URL is
  PostgreSQL, its database name contains `test` as a word (`sentinel_test`, `test_sentinel`,
  `sentinel-test-2`; not `latest` or `sentineltest`) and is a plain identifier, and it is not the
  same host, port and database as `DATABASE_URL`. Passwords are masked in messages.
- **Created automatically.** `postgres_database` (session-scoped) connects to the server's
  `postgres` database and runs `CREATE DATABASE` if the test database is missing.
- **One setup and teardown.** `postgres_engine` drops leftovers from an interrupted run, creates
  the schema, and drops it after the test. The five PostgreSQL test modules use it instead of
  their own engines; `test_database` and `test_health` use `postgres_database`.

## Verification

- `uv run python -m pytest` with `docker compose up -d db`: 710 passed, 1 skipped (directory
  symlinks are unavailable on Windows). `sentinel_test` was created by the first run.
- Development database snapshot (tables and `alembic_version`) before and after the run:
  identical.
- Stronger check: a stand-in development database, migrated to head with one
  `repository_targets` row, set as `DATABASE_URL` during a full run. Afterwards all 8 tables,
  the Alembic version and the row were unchanged. The stand-in was then dropped.
- `TEST_DATABASE_URL=.../sentinel` and `TEST_DATABASE_URL` equal to `DATABASE_URL` both stop
  the suite before any test runs, with the reasons above.
- `tests/test_test_database.py`: guard cases, and that settings and the app engine point at the
  test database.

## Repairing a development database damaged by earlier test runs

Check what is left first. If only `alembic_version` remains, the database holds no data:

```bash
docker compose exec db psql -U postgres -d sentinel -c "\\dt"
docker compose exec db psql -U postgres -d sentinel -c "DROP TABLE alembic_version"
uv run python -m alembic upgrade head      # or restart the backend container
```
