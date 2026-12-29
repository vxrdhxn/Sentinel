"""Fill a development database with demo users, targets, scans and findings (#125).

    uv run python -m backend.scripts.seed_dev_data
    docker compose exec backend python -m backend.scripts.seed_dev_data

Everything goes into the workspace with server access (see ``manage_users``). Creates only
what is missing, so running it again changes nothing. Findings are recorded
through the same persistence, risk scoring and lifecycle code as real scans, so the
dashboard, findings and scan pages show realistic data. The demo users share one
password: ``--password-stdin`` reads it from standard input, otherwise it is
``DEFAULT_PASSWORD``. Refuses to run when ``ENVIRONMENT=production``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.auth.roles import Role
from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.findings.models import NormalizedFinding, SecretType
from backend.app.findings.persistence import SessionFindingRecorder
from backend.app.findings.service import FindingService
from backend.app.models.finding import Finding, FindingStatus
from backend.app.models.user import User
from backend.app.risk.models import ExposureLevel, RiskFindingInput, RiskSecretType, RiskSource
from backend.app.risk.scorer import RiskScorer
from backend.app.scanners.models import ScannerMetadata
from backend.app.scans.models import ScanExecution, ScanExecutionStatus, ScanJob
from backend.app.scans.postgres_store import PostgresScanStore
from backend.app.scans.store import ScanRecord
from backend.app.targets.models import RepositoryProvider, RepositoryTarget
from backend.app.targets.postgres_store import PostgresTargetStore
from backend.app.workspaces.scope import set_workspace, workspace_sessions
from backend.scripts.manage_users import CommandError, create_user, server_workspace

# Development only: the script refuses to run in production.
DEFAULT_PASSWORD = "sentinel-dev-password"

USERS: tuple[tuple[str, Role], ...] = (
    ("admin@example.com", Role.ADMIN),
    ("analyst@example.com", Role.ANALYST),
    ("viewer@example.com", Role.VIEWER),
)
ANALYST = "analyst@example.com"

TARGETS: tuple[RepositoryTarget, ...] = (
    RepositoryTarget(
        id="payments-service",
        provider=RepositoryProvider.GITHUB,
        url="https://github.com/acme/payments-service",
        default_branch="main",
    ),
    RepositoryTarget(
        id="infra-terraform",
        provider=RepositoryProvider.GITLAB,
        url="https://gitlab.com/acme/infra-terraform",
        default_branch="main",
    ),
    RepositoryTarget(
        id="local-sandbox",
        provider=RepositoryProvider.GENERIC_GIT,
        url="/repos/sandbox",
    ),
)


@dataclass(frozen=True)
class DemoFinding:
    secret_type: SecretType
    location: str
    rule: str
    confidence: float = 1.0
    status: FindingStatus = FindingStatus.DISCOVERED
    owner: str | None = None
    note: str | None = None


# Per target: exposure of the repository and what its scan "found".
FINDINGS: dict[str, tuple[ExposureLevel, tuple[DemoFinding, ...]]] = {
    "payments-service": (
        ExposureLevel.PUBLIC,
        (
            DemoFinding(
                SecretType.CLOUD_CREDENTIAL,
                "config/settings.py:42",
                "aws-access-token",
                status=FindingStatus.CONFIRMED,
                owner="payments-team",
                note="Key belongs to the billing exporter; rotation scheduled.",
            ),
            DemoFinding(SecretType.API_KEY, "src/clients/stripe.py:17", "stripe-access-token"),
            DemoFinding(
                SecretType.AUTH_TOKEN,
                "scripts/deploy.sh:3",
                "github-pat",
                status=FindingStatus.REMEDIATED,
                owner="platform-team",
                note="Token revoked and the script now reads it from CI secrets.",
            ),
            DemoFinding(
                SecretType.GENERIC_CREDENTIAL, "docker-compose.yml:27", "generic-api-key", 0.6
            ),
        ),
    ),
    "infra-terraform": (
        ExposureLevel.INTERNAL,
        (
            DemoFinding(
                SecretType.PRIVATE_KEY,
                "modules/bastion/id_rsa:1",
                "private-key",
                owner="platform-team",
            ),
            DemoFinding(
                SecretType.DATABASE_CREDENTIAL,
                "environments/staging/main.tf:88",
                "generic-api-key",
                0.8,
            ),
            DemoFinding(
                SecretType.API_KEY,
                "examples/demo.tfvars:2",
                "generic-api-key",
                0.5,
                status=FindingStatus.FALSE_POSITIVE,
                note="Placeholder value from the provider's documentation.",
            ),
        ),
    ),
    "local-sandbox": (
        ExposureLevel.LOCAL,
        (DemoFinding(SecretType.ACCESS_TOKEN, ".env.example:5", "slack-bot-token", 0.9),),
    ),
}

SCANNER = ScannerMetadata(scanner_name="gitleaks", scanner_version="8.30.1", detection_method="")


@dataclass
class SeedReport:
    users: int = 0
    targets: int = 0
    scans: int = 0
    findings: int = 0

    def __str__(self) -> str:
        return (
            f"Created {self.users} user(s), {self.targets} target(s), "
            f"{self.scans} scan(s) and {self.findings} finding(s)"
        )


def seed(
    session_factory: Callable[[], Session],
    password: str,
    now: datetime | None = None,
) -> SeedReport:
    if settings.environment.strip().lower() == "production":
        raise CommandError("refusing to seed demo data with ENVIRONMENT=production")
    now = now or datetime.now(UTC)
    report = SeedReport()

    with session_factory() as db:
        for email, role in USERS:
            if db.scalar(select(User.id).where(User.email == email)) is None:
                create_user(db, email, password, role)
                report.users += 1

        workspace = server_workspace(db)
        if workspace is None:
            raise CommandError("no workspace has server access; run manage_users grant-server")
        workspace_id = workspace.id
        set_workspace(db, workspace_id)
        targets = PostgresTargetStore(db)
        for target in TARGETS:
            if targets.get(target.id) is None:
                targets.add(target)
                report.targets += 1

        seeded_ids = [target.id for target in TARGETS]
        if db.scalar(select(func.count()).where(Finding.target_id.in_(seeded_ids))):
            # Findings exist already: scans and findings were seeded before.
            return report

    session_factory = workspace_sessions(session_factory, workspace_id)
    scans = PostgresScanStore(session_factory)
    recorder = SessionFindingRecorder(session_factory)
    scorer = RiskScorer()
    for index, target in enumerate(TARGETS):
        exposure, demo_findings = FINDINGS[target.id]
        started = now - timedelta(days=len(TARGETS) - index, minutes=5)
        scan = _scan(target.id, started, ScanExecutionStatus.COMPLETED, len(demo_findings))
        scans.save(scan)
        report.scans += 1
        recorded = recorder.record(
            [
                (_normalized(target.id, demo), _risk(scorer, demo, exposure))
                for demo in demo_findings
            ],
            target_id=target.id,
            scan_id=scan.job.id,
            # Partial demo results: do not let them verify or reopen anything.
            complete=False,
        )
        report.findings += len(recorded)
        _triage(session_factory, demo_findings, [item.finding_id for item in recorded])

    failed = _scan("local-sandbox", now - timedelta(hours=2), ScanExecutionStatus.FAILED, 0)
    scans.save(failed)
    report.scans += 1
    return report


def _scan(
    target_id: str,
    started: datetime,
    status: ScanExecutionStatus,
    finding_count: int,
) -> ScanRecord:
    job = ScanJob(target_id=target_id, status=status, created_at=started)
    finished = started + timedelta(minutes=2)
    execution = ScanExecution(
        scan_id=job.id,
        status=status,
        started_at=started,
        completed_at=finished if status is ScanExecutionStatus.COMPLETED else None,
        failed_at=finished if status is ScanExecutionStatus.FAILED else None,
        finding_count=finding_count,
        error="scanner execution failed" if status is ScanExecutionStatus.FAILED else None,
    )
    return ScanRecord(job=job, execution=execution)


def _normalized(target_id: str, demo: DemoFinding) -> NormalizedFinding:
    return NormalizedFinding(
        secret_type=demo.secret_type,
        source=target_id,
        location=demo.location,
        confidence=demo.confidence,
        metadata=SCANNER.model_copy(update={"detection_method": demo.rule}),
        present_in_current_tree=True,
    )


def _risk(scorer: RiskScorer, demo: DemoFinding, exposure: ExposureLevel):  # type: ignore[no-untyped-def]
    return scorer.score(
        RiskFindingInput(
            secret_type=RiskSecretType(demo.secret_type.value),
            confidence=demo.confidence,
            exposure=exposure,
            source=RiskSource.GIT,
        )
    )


def _triage(session_factory, demo_findings, finding_ids) -> None:  # type: ignore[no-untyped-def]
    """Owners, status changes and notes, recorded as the analyst like real triage."""
    with session_factory() as db:
        service = FindingService(db)
        for demo, finding_id in zip(demo_findings, finding_ids, strict=True):
            if demo.owner is not None:
                service.change_owner(finding_id, demo.owner, actor=ANALYST)
            if demo.status is FindingStatus.REMEDIATED:
                service.change_status(finding_id, FindingStatus.CONFIRMED, actor=ANALYST)
            if demo.status is not FindingStatus.DISCOVERED:
                service.change_status(finding_id, demo.status, actor=ANALYST)
            if demo.note is not None:
                service.add_note(finding_id, demo.note, actor=ANALYST)


def main(
    argv: list[str] | None = None,
    session_factory: Callable[[], Session] = SessionLocal,
) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help=f"read the demo users' password from stdin (default: {DEFAULT_PASSWORD})",
    )
    args = parser.parse_args(argv)
    password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else DEFAULT_PASSWORD
    try:
        report = seed(session_factory, password)
    except CommandError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(report)
    if report.users:
        emails = ", ".join(email for email, _ in USERS)
        print(f"Demo users: {emails}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
