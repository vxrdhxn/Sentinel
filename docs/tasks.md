# Sentinel — Development Tasks

This document tracks the implementation progress of Sentinel. Tasks are organized by development phases and updated as features are implemented and merged.

- `[x]` Completed: merged, with the issue (or pull request) that delivered it
- `[ ]` with an issue: open, tracked by that issue
- `[ ]` *future work*: deliberately deferred; not planned for the current release

Last synced with the repository on 2026-12-27.

---

# Phase 1: Project Foundation

## Repository

- [x] Initialize repository (#1)
- [x] Create project structure (#1, #3)
- [x] Add LICENSE (#1)
- [x] Write README (#1)
- [x] Add CONTRIBUTING guide (#1)
- [x] Write Architecture documentation (#1)
- [x] Write Roadmap (#1)
- [x] Create Development Tasks (#1, #76)
- [x] Add security policy and issue templates (#76)

## Development Environment

- [x] Python environment with uv (`pyproject.toml`, `uv.lock`, `.python-version`) (#3)
- [x] Configure project dependencies (#3)
- [x] Configure code formatter: Ruff format for the backend (#8), Prettier for the frontend (#57)
- [x] Configure linter: Ruff for the backend (#8), ESLint for the frontend (#57)
- [x] Configure pre-commit hooks: Ruff, Prettier, ESLint, Gitleaks (#123)
- [x] Configure environment variables: pydantic settings and `.env.example` (#5)

## CI/CD

- [x] Configure GitHub Actions (#8)
- [x] Add lint workflow: Backend CI and Frontend CI (#8, #57), secret scanning of pull requests (#123)
- [x] Add test workflow: backend tests with PostgreSQL and Gitleaks (#8), frontend tests (#57)
- [x] Add build workflow: frontend build (#57), backend and frontend images built in CI (#75, #100)
- [x] Check frontend API types against the backend OpenAPI contract (#60)

---

# Phase 2: Backend

## Backend Foundation

- [x] Establish backend foundation (#3)
- [x] Establish database persistence layer (#6)
- [x] Establish repository and data models (#12, #15, #16)
- [x] Complete application settings (#5)
- [x] Complete logging and exception handling (#9)
- [x] Configure dependency injection: FastAPI dependencies for stores, services and scanners (#37, #38)
- [x] Establish versioned API router under `/api/v1` (#13)

## Database

- [x] Establish database models and persistence (#12)
- [x] Add database migrations (#14)
- [x] Seed development data: `seed_dev_data` (#125); `manage_users` creates accounts (#70)

## Authentication

- [x] User registration (#61)
- [x] User login (#61)
- [x] JWT authentication (#61)
- [x] Role-based access control (#70)

---

# Phase 3: Scanner Engine

## Core Scanner

- [x] Establish scanner implementation (#17)
- [x] Implement scan configuration and scanner selection (#41)
- [x] Establish end-to-end Git scanning workflow (#42)
- [x] Implement concurrent scanning: background scans bounded by `MAX_CONCURRENT_SCANS` (#71)
- [x] Scan target safety and resource limits (#71)

## Git Scanner

- [x] Local Git repository scanning (#18)
- [x] Remote repository scanning by HTTPS URL (#101)
- [x] Branch scanning: all branches with the `scan_history` option (#18, #41), a target's default branch for remote clones (#101)
- [x] Commit history scanning (#18)

## Secret Detection

- [x] Pattern matching, through Gitleaks rules (#18)
- [x] Entropy detection, through Gitleaks rules (#18)
- [x] Custom detection rules, run with Gitleaks' built-in rules (#136)
- [x] Secret validation: opt-in liveness checks for GitHub, GitLab and Slack tokens (#156)
- [x] Detection quality evaluation: labeled set, precision, recall, F1 (#97)

---

# Phase 4: Analysis Engine

## Finding Normalization

- [x] Establish finding normalization (#19, #33)
- [x] Implement finding lifecycle and status transitions (#39)
- [x] Context analysis: file context, presence in the current tree, introducing commit, same secret across locations
- [x] Ownership assignment (#62)
- [x] Automatic ownership identification from the repository's CODEOWNERS (#131)
- [x] Exposure analysis: local and public GitHub, GitLab and Bitbucket repositories detected; a requested exposure still wins
- [x] Verify remediation by rescanning targets (#98)

## Risk Assessment

- [x] Implement risk scoring (#20)
- [x] Severity calculation (#20)
- [x] Confidence scoring from rule specificity, placeholders, file context and entropy (#133)
- [x] Remediation recommendations by secret type (#129)

---

# Phase 5: Cloud Integrations

## Git Platforms

- [x] Scan repositories hosted on GitHub, GitLab and Bitbucket by HTTPS URL (#101)
- [x] GitHub platform integration: signed webhooks scan pushes and pull requests, commit statuses
- [x] GitLab platform integration: push and merge request hooks, commit statuses
- [x] Bitbucket platform integration: signed push and pull request webhooks, build statuses

## AWS

- [x] Account connection: profiles or the standard credential chain, connection check, read-only IAM policy
- [x] IAM scanning: root, stale and unused access keys
- [x] Secrets Manager integration: secrets not rotated, credentials in descriptions and tags
- [x] S3 analysis: credentials in text objects, public buckets scored as public

## Kubernetes

- [x] Cluster connection: kubeconfig contexts or in-cluster, connection check, read-only RBAC component
- [x] Secret scanning: literal env credentials, Secret values in annotations, stale Secrets
- [x] ConfigMap analysis: credentials in ConfigMap data and annotations

## CI/CD

- [x] GitHub Actions integration: runs the CLI gate (#154)
- [x] Jenkins integration: runs the CLI gate (#154)
- [x] GitLab CI integration: runs the CLI gate (#154)

---

# Phase 6: REST API

## Scan API

- [x] Establish scan API (#37)
- [x] Implement scan history API (#56)
- [x] Persist scan jobs and executions in PostgreSQL (#65)
- [x] Implement scan cancellation (#113)
- [x] Complete scan status functionality: pending, running, completed, failed, cancelled; interrupted scans failed at startup (#37, #65, #113)

## Findings API

- [x] Establish findings API (#21, #38)
- [x] Implement finding lifecycle and status transitions (#39)
- [x] Expose finding status transition API with audit trail (#59)
- [x] Establish finding ownership and remediation notes (#62)
- [x] Findings summary API (#58)
- [x] Filtering by severity, status, source, repository and owner, with pagination (#21, #38, #62)
- [x] Free-text search over repository, file path, owner and secret type (#117)
- [x] Expose remediation verification state (#98)

## Repository Targets API

- [x] Establish repository scan target model and API (#40)
- [x] Persist repository targets in PostgreSQL (#66)
- [x] Register remote repositories by URL, with URL safety checks (#101)
- [x] Update and delete targets (#115)

## User API

- [x] User profile (`GET /auth/me`) (#61)
- [x] User and role management for admins (`/users`) (#70)
- [x] Personal and team accounts with separate data, invitations and a Team page
- [x] Settings: password change that ends other sessions, read-only server configuration for admins
- [x] Personal API keys: create, revoke, optional expiry; a key acts as its owner (#144)

---

# Phase 7: Frontend

## Frontend Foundation

- [x] Bootstrap frontend application (#57)
- [x] Establish frontend layout and navigation (#63)
- [x] Establish frontend routing (#63)
- [x] Generate frontend API types from OpenAPI (#60)
- [x] Complete backend API integration: typed API client used by every page (#64)

## Dashboard

- [x] Authentication pages: login page and session handling (#74)
- [x] Self-registration page, with `SELF_REGISTRATION_ENABLED` to turn it off (#127)
- [x] Dashboard overview (#73)
- [x] Findings page: list (#69) and detail (#72)
- [x] Repository management (#67)
- [x] Scan management (#68)

## Visualization

- [x] Risk dashboard: findings by severity, status and target (#73)
- [x] Statistics (#58, #73)
- [x] Trends: daily open, opened, resolved and reopened findings, on the dashboard (#146)
- [x] Reports: CSV export of filtered findings, safe to open in spreadsheets (#148)

## Design

- [x] Redesign of every screen, with page code-splitting (#173)
- [x] Public welcome page (#174, #175)
- [x] Dashboard design in the app, new welcome, sign-in and sign-up pages, page transitions (#176)

---

# Phase 8: Security

- [x] Secure configuration: secrets as `SecretStr`, non-root containers, verified Gitleaks download (#61, #75, #100)
- [x] Refuse insecure defaults in production: development JWT secret, default database credentials, disabled login throttling (#119)
- [x] Secret masking: secret values are never stored, logged or returned (#36, #42)
- [x] Audit logging: finding audit trail (#59), rescan events (#98)
- [x] Input validation: target and scan validation (#40, #71, #101), 422 responses that never echo input (#42)
- [x] Rate limiting on login (#102)
- [x] Security headers (#102)
- [x] CORS restricted to configured origins (#102)

---

# Phase 9: Testing

## Unit Testing

- [x] Scanner tests (#17, #18)
- [x] API tests (#21, #37, #38, #61)
- [x] Service tests (#34, #36)
- [x] Database tests (#15, #65)
- [x] Separate test database; the development database is never touched (#99)

## Integration Testing

- [x] End-to-end testing (#42)
- [x] Authentication testing (#61, #70)
- [x] Scanner integration: real Gitleaks in tests and CI (#18, #42), container smoke test (#75, #100)
- [x] Cloud integration testing: the boto3 reader against a simulated AWS (moto)

---

# Phase 10: Observability

- [x] Structured logging: JSON lines with request ids and access logs (#121)
- [x] Metrics: Prometheus `/metrics` with HTTP, scan and finding metrics (#138)
- [x] Health checks: `/health` with a database check (#3, #6), container healthchecks (#75, #100)
- [x] Tracing: OpenTelemetry spans for requests, SQL and the scan pipeline, OTLP export (#158)

---

# Phase 11: Deployment

- [x] Docker support: backend image with Gitleaks (#75), frontend image (#100)
- [x] Docker Compose: database, API and frontend with one command (#75, #100)
- [x] Kubernetes manifests: kustomize base and dev overlay (#140)
- [x] Production configuration: `docker-compose.prod.yml` and docs/deployment.md (#140)
- [x] One-container image for small hosts, with a Render Blueprint and a Neon database (#177, #178)
- [x] Live site: <https://sentinel-qz0j.onrender.com>

---

# Phase 12: Future Enhancements

- [x] Plugin system: scanner and notifier plugins via entry points, allowlisted by `PLUGINS` ([docs/plugins.md](plugins.md))
- [x] Notification service: scan completed / failed events delivered by webhooks (#150)
- [x] Webhooks: signed deliveries, SSRF-safe, managed by admins (#150)
- [x] CLI: standard-library client with a CI gate (`scan --fail-on`) (#152)
- [x] SDK: Python package `sentinel-sdk` (targets, scans, findings, governance) in `sdk/`
- [x] Multi-cloud governance: policies across sources (deadlines, ownership, live and reused credentials), Governance page
- [x] AI-assisted analysis: Claude or an open model on Groq assesses a finding on request (verdict, priority, steps); metadata only, opt-in, daily limit

---

## Progress Tracking

Development progress is tracked through:

- Pull Requests (and GitHub Issues until December 2026)
- This development task checklist

Completed tasks should be marked only after implementation and verification. When a pull request is merged, check off its items here and add its number; when a task is deferred, mark it *future work*.
