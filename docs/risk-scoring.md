# Sentinel Risk Scoring

## Overview

Sentinel uses a deterministic risk scoring component to prioritize normalized secret findings.

The risk scorer is independent of scanners, APIs, authentication, and database persistence. It receives normalized finding attributes and produces a numerical risk score, severity classification, and factor breakdown.

The scoring pipeline is:

Normalized Finding → Risk Scoring → Risk Score → Severity → Governance/Prioritization

## Scoring Model

The total risk score ranges from 0 to 100.

The score is calculated from five factors:

| Factor | Maximum Score |
|---|---:|
| Secret Type | 30 |
| Detection Confidence | 20 |
| Exposure | 25 |
| Source | 10 |
| Resource Impact | 15 |
| **Total** | **100** |

### Formula

```text
Risk Score =
    Secret Type Score
  + Confidence Score
  + Exposure Score
  + Source Score
  + Resource Impact Score

### Resource impact from context

Resource impact (15 points) applies when the scan request marks the whole target as
high-impact, and also, through context analysis, to every finding in a file that can reach
pipelines or infrastructure: CI/CD definitions (`.github/workflows/`, `.gitlab-ci.yml`,
`Jenkinsfile`...), infrastructure as code (Terraform, Pulumi, CloudFormation, Ansible) and
deployment files (Kubernetes manifests, Helm charts, Compose files, Dockerfiles). See
`backend/app/analysis/context.py`.
