# Detection evaluation

How well Sentinel's scanner pipeline finds secrets, measured on a labeled set of synthetic
repositories. The full generated report is [`evaluation-report.md`](evaluation-report.md).
The evaluation set and its labeling rules are documented in
[`evaluation/README.md`](../evaluation/README.md).

## Running it

```
uv run python -m backend.scripts.evaluate_detection                      # Markdown to stdout
uv run python -m backend.scripts.evaluate_detection --format json --output report.json
uv run python -m backend.scripts.evaluate_detection --output docs/evaluation-report.md
```

Needs `git` and `gitleaks` on `PATH` (or `--gitleaks PATH`); no database. `--scan-history`
turns on the `scan_history` scan option. A run takes about ten seconds.

## Method

1. **Materialize.** Each repository in `evaluation/ground_truth.json` is created as a Git
   repository in a temporary directory, commit by commit, with synthetic values generated
   deterministically into the templates.
2. **Scan through Sentinel.** Each repository goes through `ScanOrchestrator` with
   `GitScanner`, which runs Gitleaks in `git` mode, then through `FindingNormalizer`:
   the same path an API scan takes once its target is resolved. Findings are read the way
   Sentinel stores them: repository, `path:line` location, Sentinel `SecretType`, and the
   Gitleaks rule (`detection_method`).
3. **Match.** A finding matches a ground-truth entry when repository, file and line are
   equal. Several findings on one line (the same secret in several commits) count once.
   The type does not have to match; type agreement is reported on its own.
4. **Score.**

| Metric | Definition |
|---|---|
| TP | Secret entries with a finding |
| FN | Secret entries without one |
| FP | Decoy entries with a finding, plus findings on unlabeled lines |
| TN | Decoy entries without a finding |
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| F1 | 2·TP / (2·TP + FP + FN) |
| False-positive rate | FP on decoys / decoys. Unlabeled lines are not counted as negatives, since there is no fixed number of them |
| Type accuracy | Share of TPs whose reported `SecretType` equals the labeled one |

Metrics are computed overall and per labeled `secret_type`. Decoys that imitate no
credential (hashes, UUIDs) are grouped as `untyped`. Findings on unlabeled lines count
only in the overall row. A ratio with a zero denominator is reported as `n/a`, not 0.

### What every report records

- Sentinel version, the pipeline, the Gitleaks binary's version, and the version
  `GitScanner` stamps on findings (they should agree; the adapter hardcodes it)
- Gitleaks rules: `built-in default rules` unless `GITLEAKS_CONFIG` or
  `GITLEAKS_CONFIG_TOML` is set, in which case the report names it
- The `scan_history` option, git and Python versions
- A SHA-256 digest of the manifest and every template: any change to the inputs changes it

### Reproducibility

The same inputs give the same report. Values come from seeded generators, commits have
fixed authors and dates (so the same hashes), output is sorted, ratios are rounded to four
places, and the report has no timestamp. Templates are read with normalized line endings
and `.gitattributes` keeps `evaluation/` LF, so a Windows checkout produces the same digest
as Linux. `tests/evaluation/test_runner.py` runs the evaluation twice and compares the
JSON. Two runs of the CLI on Windows gave byte-identical output.

Only the environment rows (git and Python versions) differ between machines. If the
metrics differ, the Gitleaks version or rules differ, and the report says which.

## Results

Gitleaks 8.30.1, built-in rules, `scan_history` off, dataset digest `2e38aa01...844b`:
5 repositories, 43 labeled lines (16 secrets, 27 decoys).

| Scope | Secrets | Decoys | Precision | Recall | F1 | FPR | Type accuracy |
|---|---|---|---|---|---|---|---|
| **Overall** | 16 | 27 | **0.929** | **0.813** | **0.867** | **0.037** | 0.846 |
| access_token (GitHub) | 4 | 3 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 |
| auth_token (Slack) | 3 | 1 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 |
| private_key | 2 | 2 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 |
| cloud_credential (AWS) | 4 | 8 | 1.000 | 0.750 | 0.857 | 0.000 | 0.667 |
| generic_credential (passwords) | 3 | 5 | 1.000 | 0.333 | 0.500 | 0.000 | 0.000 |
| untyped decoys | 0 | 8 | — | — | — | 0.125 | — |

`scan_history` on gives the same metrics. Gitleaks' `git` mode already reads the full
history of the checked-out branch; the option only adds other refs, and the corpus has
none.

### Findings

- **Provider-format credentials are found reliably.** Every GitHub token (classic and
  fine-grained), Slack token and webhook, and private key was found, including in `.env`
  files, test code and history-only commits. None of the 6 placeholders, 2 documented
  examples, 2 test dummies, 5 variable references, 2 low-entropy fillers or the public key
  was flagged.
- **History-only secrets are found** (3 of 3): a credential deleted from the working tree
  is still reported.
- **Passwords are the weak spot** (recall 1/3). Gitleaks has no password rule; passwords
  are only caught by the entropy-based `generic-api-key` rule.
  - A password inside a connection URI (`postgresql://user:pw@host`) is missed (`infra-10`).
    The same value assigned to `DB_PASSWORD=` is found, so the miss is the URI form.
  - A YAML `postgres_password: "..."` value is missed (`infra-08`), even with its symbols
    replaced by letters (checked separately).
- **One AWS secret access key is missed** (`pay-03`). The miss depends on the value: with
  40 other random keys on the same line, Gitleaks found 39. AWS secret keys have no
  dedicated rule, so they depend on `generic-api-key` and its entropy and stopword filters.
- **Type mapping loses information.** Secrets found by `generic-api-key` are reported as
  `unknown` (`pay-05`, a password; `legacy-02`, an AWS secret key), because `GitScanner`
  maps rule IDs to types by keyword and `generic-api-key` names no provider. They are still
  findings, but their risk score loses the type weight (0 for `unknown`, against 15 for a generic credential
  and 30 for a cloud credential in `backend/app/risk/rules.py`).
- **One false positive**: a SHA-256 key fingerprint under the JSON key
  `api_key_fingerprint` (`qa-07`), flagged by `generic-api-key` because of the keyword.
  The other 8 high-entropy non-secrets (cache key, commit SHA, UUIDs, etag, integrity
  hashes, password hash) were not flagged.

### Limitations

- **Small and synthetic.** 43 labeled lines give coarse estimates: one entry moves a
  per-type recall by 25 to 50 points. The numbers describe this set, not real-world
  prevalence.
- **Written with the scanner's formats in mind.** Synthetic tokens follow the formats
  Gitleaks' rules expect, so recall for provider tokens is an upper bound. Real leaks
  include truncated, wrapped or encoded values.
- **Generic-rule results depend on the values.** `pay-03` shows that a different seed can
  move a `generic-api-key` result. The set is fixed, so the numbers are reproducible, but
  they are one sample.
- **Line-level matching only.** A finding on the right line but for a different value on
  that line would count as a match. The rules allow two values on one line only when they
  share a label.
- **One scanner.** Only `GitScanner` (Gitleaks) is measured; no other scanner is configured
  in the registry.
