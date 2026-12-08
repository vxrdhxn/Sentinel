# CI/CD integrations

These integrations run the command-line client (`cli/sentinel.py`, see the main README) in a pipeline. They start a scan of a repository target registered in Sentinel, wait for it to finish, and fail the job when open (discovered or confirmed) findings at or above a severity remain.

## Before you start

1. **Register the repository** as a target in Sentinel (Repositories page or `POST /api/v1/targets`) and note its id.
2. **Create an API key** for an analyst or admin account (the **API keys** page, or `POST /api/v1/api-keys`). Viewers cannot start scans.
3. **Store the key as a secret** in the CI system. Never commit it or put it in a pipeline file.

Sentinel scans the target **as registered**: for a remote URL it clones the repository and scans the current tree of its default branch. It does not scan the CI job's checkout, so changes on other branches and commits that are not pushed yet are not scanned.

## GitHub Actions

```yaml
jobs:
  sentinel:
    runs-on: ubuntu-latest
    steps:
      - uses: vxrdhxn/Sentinel/integrations/github-action@main   # pin to a tag or commit
        with:
          url: https://sentinel.example.com
          token: ${{ secrets.SENTINEL_API_KEY }}
          target: payments-service
          fail-on: high        # low, medium, high (default), critical or none
          timeout: "1800"      # seconds (default 1800)
```

The action sets up Python, runs the bundled CLI, masks the token, and writes the result to the job summary. Its `exit-code` output holds the CLI's exit code.

## GitLab CI

```yaml
include:
  - remote: https://raw.githubusercontent.com/vxrdhxn/Sentinel/main/integrations/gitlab-ci/sentinel.gitlab-ci.yml

sentinel-scan:
  extends: .sentinel-scan
  variables:
    SENTINEL_TARGET: payments-service
    SENTINEL_FAIL_ON: high
```

Define `SENTINEL_URL` and `SENTINEL_TOKEN` as CI/CD variables (Settings → CI/CD → Variables), with `SENTINEL_TOKEN` **masked** and **protected**. Set `SENTINEL_CLI_REF` to a tag or commit to pin the CLI version.

## Jenkins

[`jenkins/Jenkinsfile`](jenkins/Jenkinsfile) is an example declarative pipeline. Store the key as a **Secret text** credential with the id `sentinel-api-key`. `withCredentials` exposes it to the shell as `SENTINEL_TOKEN` and masks it in the log.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Scan completed; no open findings at or above the threshold |
| `1` | Open findings at or above the threshold remain |
| `2` | The scan failed, was cancelled or timed out |
| `3` | Usage, configuration or API error (for example a rejected key or unknown target) |

Every non-zero code fails the job. To report findings without failing the build, use `fail-on: none`.
