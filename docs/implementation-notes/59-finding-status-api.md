# #59 Finding status transition API with audit trail

> **Updated by #62:** the finding response gained `owner` and `allowed_transitions`;
> events are now returned **newest first**, the event field `event_type` is exposed as
> `type`, and events also carry `finding_id`, `from_owner` and `to_owner`. See
> `62-finding-ownership-notes.md` for the current contract. The text below describes
> #59 as merged.

## Acceptance criteria

- [x] Valid transitions succeed and are persisted
- [x] Invalid transitions return 409 and change nothing
- [x] Every transition creates an audit event
- [x] Migration included

## API contract

`PATCH /api/v1/findings/{finding_id}/status`

```json
{ "status": "remediated", "comment": "Key rotated and revoked" }
```

- `status` (required): one of `discovered`, `confirmed`, `false_positive`, `remediated`.
- `comment` (optional): up to 2000 characters; blank is stored as `null`.
- Unknown fields are rejected.

| Response | When |
|---|---|
| 200 + finding (same schema as `GET /findings/{id}`) | Transition applied |
| 404 `{"detail": "Finding not found"}` | No such finding |
| 409 `{"detail": "Invalid status transition: remediated -> confirmed"}` | Not allowed by the lifecycle, including "change" to the current status |
| 422 | Invalid id, unknown status, comment too long, unknown field |
| 503 | Database unavailable |

`GET /api/v1/findings/{finding_id}/events` returns 200 with events oldest first, or 404.

```json
{
  "items": [
    {
      "id": "6f1c…",
      "event_type": "status_changed",
      "from_status": "discovered",
      "to_status": "remediated",
      "actor": "system",
      "comment": "Key rotated and revoked",
      "created_at": "2026-12-04T10:00:00Z"
    }
  ]
}
```

Differences from the issue's draft contract: the issue used `open`/`resolved`, which
are not Sentinel statuses; events also carry `id` (stable list key) and `event_type`.

Allowed transitions (from `backend/app/findings/lifecycle.py`):

```
discovered     -> confirmed, false_positive, remediated
confirmed      -> remediated, false_positive
false_positive -> confirmed
remediated     -> (terminal)
```

## Files

| File | Responsibility |
|---|---|
| `backend/app/models/finding_event.py` | `FindingEvent` model, `FindingEventType`, `SYSTEM_ACTOR`, comment limit |
| `backend/alembic/versions/3d547f30c202_add_finding_events.py` | Creates `finding_events` (after `b7d1c2e9a4f3`) |
| `backend/app/repositories/finding_event_repository.py` | Add / list events for a finding |
| `backend/app/repositories/finding_repository.py` | `get_for_update`: loads a finding with a row lock |
| `backend/app/findings/service.py` | `change_status`, `list_events` |
| `backend/app/api/v1/schemas/finding.py` | Request and event response schemas |
| `backend/app/api/v1/findings.py` | `PATCH …/status`, `GET …/events`, error mapping |
| `frontend/src/api/schema.d.ts` | Regenerated from OpenAPI (no hand edits) |

## Execution flow (PATCH)

1. `update_finding_status` validates the body (`FindingStatusUpdateRequest`).
2. `FindingService.change_status`:
   1. `FindingRepository.get_for_update` runs `SELECT … FOR UPDATE`, so concurrent
      changes to the same finding wait for each other.
   2. `FindingLifecycle.transition(current, requested)` validates or raises
      `InvalidFindingTransitionError`.
   3. Sets `finding.status`, adds a `FindingEvent`, commits once. Status and event
      are written in the same transaction, so neither exists without the other.
   4. Any error rolls back; database errors become `FindingServiceError` without
      driver details.
3. The router maps errors to 404 / 409 / 503 and returns `FindingResponse`.

## Design decisions

- **Generic event table.** `event_type` plus nullable `from_status`/`to_status`, so
  #62 can add owner-change and note events without another schema change.
- **Row lock instead of optimistic versioning.** Simple, and correct for a single
  PostgreSQL database. Alternative: a `version` column with compare-and-swap,
  which avoids holding locks but makes clients handle retries.
- **Same-status requests return 409**, as the lifecycle already defines them as
  invalid. Clients should send only transitions they offer in the UI.
- **Actor is `"system"`** until #61 (users) and #70 (RBAC) supply the real user.
- **Comments are never logged**; they may contain operational details.
- Events have no `updated_at`; they are append-only.

## Verification

```
uv run ruff check .
uv run ruff format --check .
uv run python -m pytest -q            # 464 passed (Postgres on localhost:5433)
uv run python -m alembic upgrade head / downgrade -1 / upgrade head / check
cd frontend && npm run check:api -- ./openapi.json && npm run typecheck && npm run lint && npx vitest run
```

Tests:

- `tests/findings/test_status_service.py`: service rules, ordering, rollback on DB error (SQLite)
- `tests/backend/test_finding_status_api.py`: HTTP contract with a fake service
- `tests/backend/test_findings_api.py`: end to end against PostgreSQL
- `tests/backend/test_finding_status_concurrency.py`: the row lock serializes concurrent
  changes (verified to fail when the lock is removed)

## Limitations and follow-ups

- No authentication yet; anyone who can reach the API can change status (#61, #70).
- No pagination on events; fine for realistic per-finding history sizes.
- Nothing stops a client from reopening a finding through `false_positive -> confirmed`;
  this is intended by the lifecycle rules.

## Concepts to study later

- SQLAlchemy session and transaction boundaries (`flush` vs `commit`, `rollback`)
- `SELECT … FOR UPDATE` row locks and READ COMMITTED isolation in PostgreSQL
- Append-only audit logs vs event sourcing
- Alembic revision chains and resolving parallel heads
