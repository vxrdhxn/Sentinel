# #62 Finding ownership and remediation notes

## Acceptance criteria

- [x] Owner can be set and cleared
- [x] Notes stored and returned in the events endpoint
- [x] Findings filterable by owner
- [x] Migration included

This PR also aligns the #59 contract with the frontend's provisional contract in
`frontend/src/api/pending.ts` (used by the finding detail page, #85).

## API contract

### `PATCH /api/v1/findings/{finding_id}/owner`

```json
{ "owner": "platform-team" }
```

- `owner` is required; `null`, `""` or whitespace clears it. Trimmed; max 100 characters.
- 200 + updated finding; 404; 422 (missing field, too long, not a string, unknown field); 503.
- Setting the current owner again returns 200 and records no event.

### `POST /api/v1/findings/{finding_id}/notes`

```json
{ "note": "Rotation scheduled with the payments team" }
```

- `note` is trimmed; 1 to 2000 characters. Blank is a 422.
- 201 + the created event; 404; 422; 503. The note text is the event's `comment`.

### `GET /api/v1/findings?owner=platform-team`

Exact match on owner (max 100 characters), combinable with the existing filters.

### Finding response (list and detail, and the PATCH responses)

Adds:

```json
{ "owner": "platform-team", "allowed_transitions": ["false_positive", "remediated"] }
```

`allowed_transitions` is computed from `FindingLifecycle` at response time; it is not stored.

### `GET /api/v1/findings/{finding_id}/events` (newest first)

```json
{
  "items": [
    {
      "id": "uuid",
      "finding_id": "uuid",
      "type": "owner_changed",
      "actor": "system",
      "comment": null,
      "from_status": null,
      "to_status": null,
      "from_owner": null,
      "to_owner": "platform-team",
      "created_at": "2026-12-04T10:00:00Z"
    }
  ]
}
```

| `type` | Fields set |
|---|---|
| `status_changed` | `from_status`, `to_status`, optional `comment` |
| `owner_changed` | `from_owner`, `to_owner` (either may be `null`) |
| `note_added` | `comment` (the note) |

### Changes to the #59 contract

| | #59 as merged | Now |
|---|---|---|
| Event type field | `event_type` | `type` |
| Event order | oldest first | newest first |
| `finding_id` on events | absent | present |
| `allowed_transitions` on findings | absent | present |

The database column is still `finding_events.event_type`; only the API name changed
(`FindingEventResponse.type` reads it through a validation alias).

## Files

| File | Responsibility |
|---|---|
| `backend/alembic/versions/d54979955ee1_add_finding_owner.py` | `findings.owner` (indexed), `finding_events.from_owner` / `to_owner`; revises `d15e37c9270f` (#89) |
| `backend/app/models/finding.py` | `owner` column, `OWNER_MAX_LENGTH` |
| `backend/app/models/finding_event.py` | New event types and owner columns, `NOTE_MAX_LENGTH` |
| `backend/app/repositories/finding_repository.py` | `owner` filter in `list_filtered` |
| `backend/app/repositories/finding_event_repository.py` | Newest-first ordering |
| `backend/app/findings/service.py` | `change_owner`, `add_note`, `FindingFilters.owner` |
| `backend/app/api/v1/schemas/finding.py` | Request schemas, `allowed_transitions`, event response |
| `backend/app/api/v1/findings.py` | New endpoints and `owner` query parameter |
| `frontend/src/api/schema.d.ts` | Regenerated |
| `frontend/src/mocks/data.ts` | Seed findings get `owner` and `allowed_transitions` so mocks match the generated types |

## Execution flow

- **Owner:** `update_finding_owner` validates and normalizes the body. Then
  `FindingService.change_owner` locks the row (`get_for_update`) and compares it with the
  current owner. If they differ, it sets the owner, adds an `owner_changed` event and
  commits once. If they're the same, it rolls back to release the lock and returns.
- **Note:** `add_finding_note` validates the body. Then `FindingService.add_note`
  checks that the finding exists, adds a `note_added` event and commits. It returns the
  event, and the API responds with 201.
- Errors are mapped exactly as in #59: 404, 503 with no database details, and logs never
  include note text.

## Design decisions

- **Owner is free text** (team or person), up to 100 characters, as the issue asks.
  Once users exist (#61), it could become a reference to a user or team. That would
  need a migration.
- **No row lock for notes:** a note doesn't depend on the finding's current state.
- **Unchanged owner isn't an error.** Unlike a status change to the current status
  (409), re-saving the same owner is harmless, so it returns 200. This matches the
  frontend mocks.
- **Newest-first events,** to match the timeline UI. Ties on `created_at` break on `id`.
  That order is arbitrary but stable.

## Verification

```
uv run ruff check . && uv run ruff format --check .
uv run python -m pytest -q                 # 522 passed, 1 skipped (Windows symlinks); Postgres on localhost:5433
alembic upgrade head / downgrade -1 / upgrade head / check / heads   # scratch DB, single head
cd frontend && npm run check:api -- ./openapi.json && npm run typecheck && npm run lint
npx vitest run                             # 158 passed
```

Tests:

- `tests/findings/test_ownership_service.py`: set/reassign/clear owner, no-op, notes,
  mixed history order, rollback on DB error, owner filter (SQLite)
- `tests/backend/test_finding_ownership_api.py`: HTTP contract, validation,
  `allowed_transitions` per status
- `tests/backend/test_findings_api.py`: end to end against PostgreSQL
- #59 tests updated for newest-first order and the new event fields

## Limitations and follow-ups

- The frontend still uses `pending.ts`. Switching to the generated types and deleting
  it is frontend work (sryureddy).
- The mock list handler returns stored seed rows, so `allowed_transitions` in mock
  list items can go stale after a mock status change. Detail responses are recalculated.
- Event order relies on `created_at` with microsecond resolution. Events written within
  the same microsecond would be ordered by random `id`.
- No authentication: the actor is `"system"` (#61, #70).
- No pagination on events.

## Concepts to study later

- Pydantic `computed_field` and validation aliases with `from_attributes`
- `mode="before"` vs `mode="after"` validators, and why trimming must happen before length checks
- PATCH semantics: idempotent updates vs recorded no-ops
