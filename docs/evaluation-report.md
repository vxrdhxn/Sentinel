# Sentinel detection evaluation

## Configuration

| Setting | Value |
|---|---|
| sentinel_version | `0.1.0` |
| pipeline | `ScanOrchestrator -> GitScanner -> FindingNormalizer` |
| gitleaks_version | `8.30.1` |
| scanner_versions_reported | `['8.30.1']` |
| gitleaks_rules | `built-in default rules` |
| scan_history | `False` |
| matching | `repository + file + line` |
| git_version | `git version 2.55.0.windows.5` |
| python_version | `3.13.14` |

## Dataset

| Property | Value |
|---|---|
| digest | `2e38aa01120a0778c3ec860b58a4910d92e135834cb1e9c6c725ee85cbfd844b` |
| repositories | `5` |
| entries | `43` |
| secrets | `16` |
| decoys | `27` |

## Metrics

| Scope | Secrets | Decoys | TP | FP | FN | TN | Precision | Recall | F1 | FPR | Type accuracy |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **overall** | 16 | 27 | 13 | 1 | 3 | 26 | 0.9286 | 0.8125 | 0.8667 | 0.0370 | 0.8462 |
| access_token | 4 | 3 | 4 | 0 | 0 | 3 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| auth_token | 3 | 1 | 3 | 0 | 0 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| cloud_credential | 4 | 8 | 3 | 0 | 1 | 8 | 1.0000 | 0.7500 | 0.8571 | 0.0000 | 0.6667 |
| generic_credential | 3 | 5 | 1 | 0 | 2 | 5 | 1.0000 | 0.3333 | 0.5000 | 0.0000 | 0.0000 |
| private_key | 2 | 2 | 2 | 0 | 0 | 2 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| untyped | 0 | 8 | 0 | 1 | 0 | 7 | 0.0000 | n/a | 0.0000 | 0.1250 | n/a |

FP in the overall row includes detections on unlabeled lines; per-type rows count labeled entries only. FPR = FP on decoys / decoys.

## Detection by category

| Category | Label | Entries | Detected |
|---|---|---|---|
| connection_string | secret | 1 | 0 |
| documented_example | decoy | 2 | 0 |
| dotenv | secret | 2 | 2 |
| env_reference | decoy | 5 | 0 |
| hardcoded | secret | 7 | 5 |
| high_entropy_non_secret | decoy | 9 | 1 |
| history_only | secret | 3 | 3 |
| key_file | secret | 2 | 2 |
| low_entropy_filler | decoy | 2 | 0 |
| placeholder | decoy | 6 | 0 |
| public_key | decoy | 1 | 0 |
| test_directory | secret | 1 | 1 |
| test_dummy | decoy | 2 | 0 |

## Missed secrets (false negatives)

| Entry | Location | Type | Category |
|---|---|---|---|
| infra-08 | `infra-deploy/ansible/group_vars/db.yml:2` | generic_credential | hardcoded |
| infra-10 | `infra-deploy/scripts/backup.sh:3` | generic_credential | connection_string |
| pay-03 | `payments-service/config/settings.py:8` | cloud_credential | hardcoded |

## Flagged decoys (false positives)

| Entry | Location | Category | Rules |
|---|---|---|---|
| qa-07 | `qa-fixtures/tests/fixtures/users.json:6` | high_entropy_non_secret | generic-api-key |

## Detected with a different type

| Entry | Expected | Reported | Rules |
|---|---|---|---|
| legacy-02 | cloud_credential | unknown | generic-api-key |
| pay-05 | generic_credential | unknown | generic-api-key |

## Detections on unlabeled lines

None.
