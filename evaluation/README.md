# Detection evaluation set

A labeled set of synthetic repositories for measuring Sentinel's detection quality (#97).
The method and the latest results are in [`docs/evaluation.md`](../docs/evaluation.md).

```
uv run python -m backend.scripts.evaluate_detection
```

## Contents

| Path | What it is |
|---|---|
| `ground_truth.json` | The manifest: the repositories (commits -> template files) and one entry per labeled line |
| `corpus/<repository>/*.tmpl` | File templates. `{{gen:<generator>}}` marks a synthetic value |

The five repositories:

| Repository | What it covers |
|---|---|
| `payments-service` | Hardcoded AWS and database credentials in Python, a committed `.env`, a README with placeholders |
| `infra-deploy` | Private key files, a public key, Terraform, Ansible variables, a connection string, alerting config |
| `web-frontend` | A hardcoded GitHub token and Slack webhook among commit SHAs, UUIDs and integrity hashes |
| `legacy-monolith` | Credentials committed, then deleted in a later commit: present only in history |
| `qa-fixtures` | Test code: dummy credentials, the AWS example key, fixture hashes, one real-format token |

## No real credentials

The committed files contain no credential-shaped values. Each `{{gen:...}}` marker is
replaced when the repositories are materialized, with a value drawn from a random number
generator seeded by SHA-256 of (repository, path, marker index, generator name). The values
have the format of real credentials and are random, so they are not valid for any service.
Rendering is deterministic: every run produces the same bytes, the same commits and the
same commit hashes (fixed author, committer and dates).

`tests/evaluation/test_dataset.py` fails if a credential-shaped literal is committed to the
corpus. The only exceptions are obvious dummies: the AWS documentation key ending in
`EXAMPLE` and fillers such as `ghp_xxxx...`. The evaluation report never contains generated
values. A test checks that too.

The generators are in `backend/evaluation/dataset.py` (`GENERATORS`).

## Ground truth

Each entry in `ground_truth.json` labels one line:

| Field | Meaning |
|---|---|
| `id` | Stable identifier, e.g. `pay-03` |
| `repository`, `file`, `line` | The location, as it appears in the materialized repository (1-based line). For a multi-line value such as a private key, the first line |
| `label` | `secret` or `decoy` |
| `secret_type` | Sentinel's finding type (`SecretType`): the type a correct detection should report. For a decoy, the type it imitates; `null` for high-entropy values that imitate no credential |
| `category` | Why the line is in the set (see below) |
| `note` | A short human description. Never the value |

Categories for secrets: `hardcoded`, `dotenv`, `key_file`, `connection_string`,
`history_only` (deleted from the working tree, still in a commit), `test_directory`.

Categories for decoys: `placeholder`, `documented_example`, `test_dummy`, `env_reference`,
`low_entropy_filler`, `high_entropy_non_secret`, `public_key`.

## Labeling rules

1. **A line is a secret if the value on it would grant access were it real.** Format-valid,
   random-looking credentials are secrets: a reviewer cannot tell them from live ones.
2. **A line is a decoy if it looks like a credential but would grant nothing**: a
   placeholder (`<your-key>`, `changeme`, `<set me>`), a documented example (AWS's
   `AKIAIOSFODNN7EXAMPLE`), a readable test dummy (`xoxb-test-token`, `hunter2`), a
   reference to a variable or vault (`os.environ[...]`, `var.x`, `{{ vault_x }}`), a
   low-entropy filler, a hash, identifier or checksum, or a public key.
3. **Location does not decide the label.** A format-valid token under `tests/` is still a
   secret (`qa-03`). Teams do commit live credentials to test code.
4. **A secret deleted in a later commit is still a secret** (`history_only`): it remains
   readable in the history.
5. **Every line without an entry is a non-secret.** A detection on an unlabeled line counts
   as a false positive. It either is one, or it shows a missing label: review it and add an
   entry if the line belongs in the set.
6. **One entry per line.** Do not put two candidate values on one line unless they share a
   label (a password hash and its salt, `qa-06`).

## Changing the set

1. Add or edit templates under `corpus/`, and the commits that write them in
   `ground_truth.json`. A path can be written by only one commit, so line numbers stay
   unambiguous. Template names need not match repository paths: `.env` files are stored
   as `dotenv.tmpl` because the root `.gitignore` excludes `.env*`.
2. Add an entry for every generated value and every decoy.
3. Run `uv run python -m pytest tests/evaluation`. `validate()` reports generated values
   without an entry and entries that point at missing or blank lines.
4. Regenerate the report (see `docs/evaluation.md`). The dataset digest changes with any
   edit, so old results cannot be mistaken for new ones.
