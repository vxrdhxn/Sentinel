# #98 Verify remediation by rescanning targets

## Acceptance criteria

- [x] A rescan marks a remediated, no-longer-detected finding as verified
- [x] A remediated finding that is detected again is reopened (as `confirmed`) and flagged `regressed`
- [x] Every automatic change appears in the finding's audit history (`verification_changed`
  events, actor `scan:<scan id>`)
- [x] Tests cover verified, regressed and unchanged findings (`tests/findings/test_verification.py`,
  `tests/e2e/test_remediation_verification.py`)

## Behaviour

After a scan of a target completes, `RemediationVerifier` compares every finding of that
target with the scan's detections. A detection belongs to a finding when persistence resolves
it to that finding's row: same detection fingerprint and location.

| Finding status         | Detected in current tree    | Detected only in history | Not detected   |
|------------------------|-----------------------------|--------------------------|----------------|
| remediated             | reopened as `confirmed`, `regressed` | `verified` (event warns: still in history) | `verified` |
| discovered / confirmed | `not_detected` cleared      | `not_detected` cleared   | `not_detected` |
| false_positive         | unchanged                   | unchanged                | unchanged      |

- **Open findings never change status automatically.** `not_detected` is a flag, recorded
  once. It is cleared, with another event, if a later scan detects the finding again.
- **A verified finding is not re-verified** by every later scan. The verifying scan and time
  stay those of the first verification.
- **A manual status change clears the verification fields**, so they always describe what scans
  found since the last human decision. The `status_changed` event records the cleared value in
  `from_verification`. A regressed finding the user remediates again is verified afresh by the
  next clean scan.

## Current tree vs history

Gitleaks' `git` mode reads the whole history, so a secret deleted from the code is still
detected. Read literally, the issue would reopen every remediated secret that was rotated
and deleted but not purged from history, on every rescan. We decided: **only a detection
still in the current tree (HEAD) counts against a remediation.**

- `GitScanner` sets `ScanResult.present_in_current_tree` for each detection by reading the
  file at HEAD (`git show HEAD:<path>`, cached per file) and checking whether the detected
  secret is in it. The secret is compared in memory only; it is never stored, logged or
  returned.
- `None` (git missing, git failed, no HEAD, or a scanner that cannot tell) counts as present:
  when in doubt, a remediation is not verified.
- Several detections of one finding (the same line in several commits) are combined: any
  detection in the current tree wins.

## Incomplete scans

A finding missing from a scan proves nothing when the scan was cut short. `ScanOrchestrator`
now reports `truncated` when `max_findings` dropped results or skipped scanners; the scan
service then passes `complete=False` to the recorder, which persists the findings but skips
verification. Failed scans never reach the recorder. A scan with no findings still runs
verification: that is when every remediation is confirmed. Before this change the recorder
returned early on empty results.

## Data and API

| Change | Where |
|---|---|
| `findings.verification_status` (`verified` / `regressed` / `not_detected` / NULL, indexed), `verification_scan_id` (FK `scan_jobs`), `verification_updated_at` | `backend/app/models/finding.py` |
| `finding_events.from_verification`, `to_verification`; event type `verification_changed` | `backend/app/models/finding_event.py` |
| Migration `c4e7a9d2b1f6` (down: `f3b9d6a2c4e1`) | `backend/alembic/versions/` |
| `FindingResponse.verification_*`, `FindingEventResponse.from/to_verification` | `backend/app/api/v1/schemas/finding.py` |
| Regenerated `schema.d.ts`; `describeEvent` handles `verification_changed`; mocks carry the new fields and clear them on status change | `frontend/src/` |

All changes of one scan (persisted findings, status changes, events) commit in one
transaction. The target's findings are locked (`SELECT ... FOR UPDATE`, ordered by ID) while
they are reconciled, so two concurrent scans of one target cannot interleave.

## Verification

- `uv run python -m pytest`, with Postgres up: all pass. New: 22 verification tests, 4
  GitScanner current-tree tests (real Gitleaks), 2 end-to-end API tests (real Gitleaks:
  scan -> remediate -> delete -> rescan verified -> re-add -> rescan regressed; and an open
  finding purged from history flagged `not_detected`), truncation and `complete` tests.
- Migration on a scratch Postgres database: `upgrade head`, `alembic check` (no drift),
  `downgrade -1`, `upgrade head`.
- The scan -> remediate -> verify -> regress scenario was also run against Postgres with
  enforced foreign keys.
- Frontend: `npm run typecheck`, `npm run lint`, `npm test` (293 passed), `check:api` up to date.

## Limitations

- **Matching is by fingerprint and location.** A secret that moves to another line becomes a
  new finding, and the old one counts as no longer detected. When the old one was remediated,
  it is verified while the new one is open. The secret is not lost, but the link between the
  two is.
- **One scanner.** Findings do not store which scanner produced them, so a scan that ran a
  subset of scanners would flag the others' findings `not_detected`. Only `git` exists today.
- **Rotation cannot be observed.** A history-only secret is verified with a reminder to rotate
  it; Sentinel cannot check that it was.
