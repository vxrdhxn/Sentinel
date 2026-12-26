# Roadmap

## Vision

Sentinel aims to become a comprehensive cloud-native secret security platform that helps organizations discover, analyze, govern, and remediate exposed secrets across modern software ecosystems.

This project focuses on providing deep contextual analysis rather than simple secret detection, enabling security teams to understand ownership, exposure, business impact, and remediation priorities.

---

## Status (December 2026)

| Phase | Status |
|---|---|
| 1. Foundation | Done |
| 2. Secret discovery | Done (local and remote Git repositories, custom rules) |
| 3. Analysis & risk assessment | Done (risk scoring, context, exposure, ownership, confidence) |
| 4. Cloud integrations | AWS, Kubernetes and CI/CD done |
| 5. Governance & lifecycle | Done (lifecycle, verification, audit trail, governance policies) |
| 6. User experience | Done (welcome page, dashboard, search, trends, CSV reports, webhooks, user management) |
| 7. Extensibility | Done (plugins, REST API, Python SDK, CLI, Git platform integrations) |

Sentinel is live at <https://sentinel-qz0j.onrender.com>. The item-by-item checklist is in [tasks.md](tasks.md).

---

# Phase 1 : Foundation

Establish the core architecture and development environment required for future features. 

### Goals

 - Build a modular backend architecture.
 - Design the database schema.
 - Establish coding standards.
 - Configure development tooling.
 - Implement CI workflows.
 - Prepare project documentation.

### Success Criteria

 - Stable project structure.
 - Automated builds and testing.
 - Developer onboarding documentation.
 - Maintainable architecture.

---

# Phase 2 : Secret Discovery

Introduce the core scanning capabilities of Sentinel.

### Goals

 - Scan local git repositories.
 - Detect common secret patterns.
 - Support configurable scanning rules.
 - Stores scan results.
 - Expose scanning through REST APIs.

### Success Criteria

 - Reliable repository scanning.
 - Accurate secret detection.
 - Persistent scan history.

---

# Phase 3 : Analysis & Risk Assessment

Transform detected secrets into actionable security findings.

### Goals

 - Context-aware analysis.
 - Risk scoring.
 - Ownership identification. 
 - Exposure assessment.
 - Secret classification.

### Success Criteria

 - Prioritized findings.
 - Meaningful risk scores.
 - Reduced false positives.

---

# Phase 4 – Cloud Integrations

Expand Sentinel beyond source code repositories.

### Goals

 - Kubernetes integration.
 - AWS integration.
 - CI/CD integrations.
 - Infrastructure scanning.

### Success Criteria

 - Multi-source secret discovery.
 - Unified security findings.
 - Consistent analysis pipeline.

---

# Phase 5 – Governance & Lifecycle

Provide long-term management of discovered secrets.

### Goals

 - Secret lifecycle tracking.
 - Remediation workflows.
 - Ownership management.
 - Audit history.
 - Policy enforcement.

### Success Criteria

 - Complete lifecycle visibility.
 - Actionable remediation guidance.
 - Governance capabilities.

---

# Phase 6 – User Experience

Improve accessibility and usability.

### Goals

 - Web dashboard.
 - Search and filtering.
 - Reporting.
 - Notifications.
 - User management.

### Success Criteria

 - Intuitive interface.
 - Efficient investigation workflow.
 - Clear reporting capabilities.

---

# Phase 7 – Extensibility

Enable organizations and contributors to customize Sentinel.

### Goals

 - Plugin architecture.
 - Custom scanners.
 - External integrations.
 - Public APIs.
 - SDK support.

### Success Criteria

 - Third-party extensions.
 - Well-defined extension interfaces.
 - Community-driven ecosystem.

---

# Long-Term Vision

The long-term objective is to evolve Sentinel into a complete cloud security platform capable of discovering, analyzing, governing, and monitoring sensitive credentials across cloud-native environments while remaining modular, extensible, and community-driven