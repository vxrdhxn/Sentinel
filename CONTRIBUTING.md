# Contributing to Sentinel

Thank you for contributing to Sentinel!

## Development Workflow

1. Choose an existing issue or discuss a new feature.
2. Check its dependencies and acceptance criteria.
3. Create a dedicated branch from the latest `main`.
4. Implement the change in small, focused commits.
5. Run relevant tests and checks.
6. Update documentation where necessary.
7. Open a pull request referencing the issue.
8. Address review feedback before merging.

## Task Ordering and Dependencies

Sentinel development follows a dependency-driven approach.

### Backend

Backend foundation and shared data models should be established before dependent API features. Scanner implementation, finding normalization, risk scoring, and persistence provide the foundation for scan and findings APIs.

### Frontend

Frontend work should use the established backend API contracts. API schemas and generated frontend types should remain synchronized with the OpenAPI specification.

### Cross-layer features

For features involving both frontend and backend:

1. Establish the backend contract.
2. Implement and verify backend functionality.
3. Update or generate frontend API types.
4. Integrate the frontend.
5. Verify the complete end-to-end workflow.

If a task depends on another issue, complete or coordinate that dependency before implementation.

## Pre-commit Hooks

Hooks check each commit for lint and formatting problems and for leaked secrets. Set them up once:

```bash
uv sync --dev
uv run pre-commit install
(cd frontend && npm ci)   # for the Prettier and ESLint hooks
```

The secrets hook runs [Gitleaks](https://github.com/gitleaks/gitleaks#installing) on staged changes, so `gitleaks` must be on your `PATH`. Run every hook on the whole repository with `uv run pre-commit run --all-files`.

| Hook | What it does |
|---|---|
| Ruff | Lints (with fixes) and formats Python |
| Prettier, ESLint | Formats and lints the frontend |
| Gitleaks | Blocks commits that add secrets |
| Basic checks | Merge conflict markers, YAML/JSON/TOML syntax, files over 1 MB |

Tests and the detection evaluation need fake secrets on purpose. `.gitleaks-repo.toml` allows them under `tests/`, `backend/evaluation/` and `evaluation/` only; add new fixtures there rather than widening the allowlist. CI runs the same Gitleaks scan on every pull request (`.github/workflows/secrets.yml`), so skipping the hook does not skip the check.

## Pull Requests

- Keep changes focused on one issue.
- Reference the relevant issue using `Closes #<issue-number>` when appropriate.
- Explain the implementation and testing performed.
- Do not commit credentials, API keys, tokens, or real secrets.
- Request review before merging.

## Testing

Run the relevant tests for the components you change. Include test results and any known limitations in your pull request.

Backend tests that need PostgreSQL use their own database, `sentinel_test`, created automatically
(see "Running the tests" in the README). When a test needs PostgreSQL, request the shared fixtures
from `tests/conftest.py` instead of creating an engine:

- `postgres_engine`: an engine on the test database with a fresh schema, dropped after the test
- `postgres_database`: the test database URL, for tests that only need the server to be up

Do not call `create_engine(settings.database_url)` or `Base.metadata.drop_all` on any other
database in tests.