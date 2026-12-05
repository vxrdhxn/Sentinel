# #97 Detection evaluation harness and metrics

## Acceptance criteria

- [x] The evaluation set and ground truth are committed and documented
  (`evaluation/ground_truth.json`, `evaluation/corpus/`, `evaluation/README.md`)
- [x] One command produces a metrics report
  (`uv run python -m backend.scripts.evaluate_detection`, Markdown or `--format json`)
- [x] Results can be reproduced: two runs give byte-identical JSON (tested in
  `tests/evaluation/test_runner.py`)
- [x] Results and the method are written up in `docs/evaluation.md`, with the generated
  report in `docs/evaluation-report.md`

## Files

| File | Purpose |
|---|---|
| `evaluation/ground_truth.json` | Repositories (commits -> templates) and 43 labeled lines |
| `evaluation/corpus/**.tmpl` | File templates with `{{gen:...}}` markers for synthetic values |
| `evaluation/README.md` | The set, labeling rules, how to change it |
| `backend/evaluation/dataset.py` | Manifest schema, generators, rendering, validation, materialization |
| `backend/evaluation/metrics.py` | Matching and metrics (pure functions) |
| `backend/evaluation/runner.py` | Materialize, scan through `ScanOrchestrator`, record configuration |
| `backend/evaluation/report.py` | JSON and Markdown rendering |
| `backend/scripts/evaluate_detection.py` | The command |
| `tests/evaluation/` | Dataset, metrics and end-to-end tests (the last skip without Gitleaks) |
| `.gitattributes` | `evaluation/**` stays LF so the dataset digest is the same on Windows |

## Decisions

- **Values are generated, not committed.** Committing format-valid tokens would trip GitHub
  push protection and any secret scan of this repository, and the issue asks for no real
  credentials. Templates hold `{{gen:...}}` markers; a seeded RNG fills them in. A test fails
  if a credential-shaped literal is committed.
- **Evaluate through the orchestrator, not the raw Gitleaks JSON.** Locations, types and
  deduplication are measured as Sentinel reports them, so adapter bugs (such as the type
  mapping of `generic-api-key`) show up in the metrics.
- **Ground-truth types are Sentinel `SecretType` values**, the taxonomy findings carry
  after normalization. A detection still matches when its type differs; type accuracy is
  reported separately.
- **FPR counts decoys only.** Unlabeled lines are non-secrets by rule, and findings on them
  count in precision, but they have no fixed count to divide by.
- **No timestamp in the report.** It would make every run differ; the dataset digest and
  versions identify a result instead.
- **`backend/evaluation/` is not part of the app.** Nothing under `backend/app` imports
  it. It is in `backend/` to share the import root and lint config; the Docker image copies it
  but never runs it.

## Verification (local, Windows 11, Gitleaks 8.30.1, git 2.55, Python 3.13.14)

- `uv run python -m pytest tests/evaluation`: 29 passed.
- Two CLI runs with `--format json`: byte-identical. `--scan-history`: same metrics.
- `uv run ruff check .` and `uv run ruff format --check .`: clean.
- Full suite without Postgres running: the only failures and errors are in the tests that
  need the database (`test_database`, `test_health`, Postgres stores and APIs), unrelated
  to this change.
- Results: precision 0.929, recall 0.813, F1 0.867, FPR 0.037. The findings are in
  `docs/evaluation.md`.

## Follow-ups (not in scope)

- `GitScanner` maps `generic-api-key` to `unknown`, which zeroes the type weight in
  risk scoring. The rule's keyword (password, secret key) could inform the type.
- Gitleaks misses passwords in connection URIs; a custom rule would close it. Re-run the
  evaluation after any rule change.
- `GitScanner` hardcodes `scanner_version="8.30.1"`. The report records both it and the
  binary's version, so a mismatch is visible.
