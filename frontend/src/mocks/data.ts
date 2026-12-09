/**
 * In-memory data behind the mock API. Typed against the generated contract, so mocks stop
 * compiling if the backend schema changes. Values are fake; no real secrets.
 */
import type {
  AIAnalysis,
  ApiKey,
  DetectionRule,
  ExposureLevel,
  GovernancePolicy,
  PlatformCheck,
  Webhook,
  Finding,
  FindingEvent,
  RepositoryTarget,
  ScanStatus,
  ServerSettings,
} from '../api/types.ts'
import { ALLOWED_TRANSITIONS } from './lifecycle.ts'

const BASE_TIME = Date.parse('2026-11-30T09:00:00Z')

function at(minutes: number): string {
  return new Date(BASE_TIME + minutes * 60_000).toISOString()
}

function seedTargets(): RepositoryTarget[] {
  return [
    {
      id: 'payments-service',
      provider: 'github',
      url: 'https://github.com/acme/payments-service.git',
      default_branch: 'main',
    },
    {
      id: 'infra-terraform',
      provider: 'gitlab',
      url: 'https://gitlab.com/acme/infra/terraform.git',
      default_branch: 'main',
    },
    {
      id: 'local-sandbox',
      provider: 'generic_git',
      url: '/srv/git/sandbox',
      default_branch: null,
    },
  ]
}

/** Context analysis for some seed findings, by seed number. */
const SEED_CONTEXT: Record<number, Partial<Finding>> = {
  1: {
    file_context: 'configuration',
    in_current_tree: true,
    commit_sha: '9f1c2d3e4b5a69788796a5b4c3d2e1f0a9b8c7d6',
    commit_author: 'Dev One',
    committed_at: '2026-10-02T08:15:00Z',
  },
  2: { file_context: 'source', in_current_tree: false },
  4: { file_context: 'infrastructure', in_current_tree: true },
}

/** Seed findings holding the same secret value (linked by GET /findings/{id}/related). */
export const SAME_VALUE_GROUPS: readonly (readonly number[])[] = [[1, 4]]

function seedFindings(): Finding[] {
  const rows: [string, Finding['severity'], Finding['status'], number, string, number][] = [
    ['payments-service', 'critical', 'discovered', 92.0, 'config/settings.py', 12],
    ['payments-service', 'high', 'confirmed', 62.0, 'scripts/deploy.sh', 3],
    ['payments-service', 'medium', 'discovered', 41.5, 'docker-compose.yml', 27],
    ['infra-terraform', 'critical', 'discovered', 85.0, 'modules/iam/main.tf', 44],
    ['infra-terraform', 'high', 'false_positive', 57.0, 'examples/demo.tfvars', 2],
    ['infra-terraform', 'low', 'remediated', 18.0, 'README.md', 88],
    ['local-sandbox', 'medium', 'discovered', 33.0, '.env.example', 5],
  ]
  const types: NonNullable<Finding['secret_type']>[] = [
    'cloud_credential',
    'access_token',
    'generic_credential',
    'cloud_credential',
    'api_key',
    'private_key',
    'auth_token',
  ]
  return rows.map(([repository, severity, status, risk, file, line], index) => ({
    id: `00000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
    secret_id: `10000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
    secret_type: types[index] ?? 'unknown',
    source: 'git',
    repository,
    file_path: file,
    line_number: line,
    confidence: 1.0,
    risk_score: risk,
    severity,
    status,
    owner: SEED_OWNERS[index + 1] ?? null,
    ...(SEED_VERIFICATION[index + 1] ?? {
      verification_status: null,
      verification_scan_id: null,
      verification_updated_at: null,
    }),
    ...SEED_CONTEXT[index + 1],
    // The second finding's token was checked and is still live (#156).
    liveness: index === 1 ? 'active' : null,
    liveness_checked_at: index === 1 ? at(index * 7 + 1) : null,
    allowed_transitions: [...ALLOWED_TRANSITIONS[status]],
    created_at: at(index * 7),
    updated_at: at(index * 7 + 3),
  }))
}

function seedScans(): ScanStatus[] {
  return [
    {
      scan_id: '20000000-0000-4000-8000-000000000001',
      execution_id: '30000000-0000-4000-8000-000000000001',
      target_id: 'payments-service',
      status: 'completed',
      created_at: at(0),
      started_at: at(0),
      completed_at: at(2),
      failed_at: null,
      cancelled_at: null,
      finding_count: 3,
      error: null,
    },
    {
      scan_id: '20000000-0000-4000-8000-000000000002',
      execution_id: '30000000-0000-4000-8000-000000000002',
      target_id: 'infra-terraform',
      status: 'completed',
      created_at: at(20),
      started_at: at(20),
      completed_at: at(23),
      failed_at: null,
      cancelled_at: null,
      finding_count: 3,
      error: null,
    },
    {
      scan_id: '20000000-0000-4000-8000-000000000003',
      execution_id: '30000000-0000-4000-8000-000000000003',
      target_id: 'local-sandbox',
      status: 'failed',
      created_at: at(40),
      started_at: at(40),
      completed_at: null,
      failed_at: at(41),
      cancelled_at: null,
      finding_count: 0,
      error: 'scanner execution failed',
    },
  ]
}

const SEED_OWNERS: Record<number, string> = { 2: 'payments-team', 6: 'platform-team' }

/** Finding 6 (remediated) was verified by the infra-terraform scan. */
const SEED_VERIFICATION: Record<
  number,
  Pick<Finding, 'verification_status' | 'verification_scan_id' | 'verification_updated_at'>
> = {
  6: {
    verification_status: 'verified',
    verification_scan_id: '20000000-0000-4000-8000-000000000002',
    verification_updated_at: at(103),
  },
}

/** History for some seeded findings. */
function seedEvents(): FindingEvent[] {
  const event = (
    n: number,
    finding: number,
    minutes: number,
    fields: Partial<FindingEvent> & Pick<FindingEvent, 'type'>,
  ): FindingEvent => ({
    id: `40000000-0000-4000-8000-${String(n).padStart(12, '0')}`,
    finding_id: `00000000-0000-4000-8000-${String(finding).padStart(12, '0')}`,
    actor: 'system',
    comment: null,
    from_status: null,
    to_status: null,
    from_owner: null,
    to_owner: null,
    from_verification: null,
    to_verification: null,
    created_at: at(minutes),
    ...fields,
  })
  return [
    event(1, 2, 30, {
      type: 'status_changed',
      from_status: 'discovered',
      to_status: 'confirmed',
      comment: 'Verified the token is live',
    }),
    event(2, 2, 31, { type: 'owner_changed', to_owner: 'payments-team' }),
    event(3, 2, 35, { type: 'note_added', comment: 'Rotation scheduled with the payments team' }),
    event(4, 5, 60, {
      type: 'status_changed',
      from_status: 'discovered',
      to_status: 'false_positive',
      comment: 'Example value from documentation',
    }),
    event(5, 6, 90, {
      type: 'status_changed',
      from_status: 'discovered',
      to_status: 'remediated',
      comment: 'Key rotated and revoked',
    }),
    event(6, 6, 103, {
      type: 'verification_changed',
      actor: 'scan:20000000-0000-4000-8000-000000000002',
      to_verification: 'verified',
      comment: 'Remediation verified by scan 20000000-0000-4000-8000-000000000002: not detected.',
    }),
  ]
}

export interface MockDb {
  targets: RepositoryTarget[]
  findings: Finding[]
  scans: ScanStatus[]
  rules: DetectionRule[]
  /** API keys with their owner's email; `key` is kept so tests can authenticate with it. */
  apiKeys: (ApiKey & { owner: string; key: string })[]
  webhooks: (Webhook & { secret: string })[]
  /** How many times each scan has been polled; drives pending -> running -> completed. */
  scanPolls: Map<string, number>
  /** Exposure requested when each scan was started; absent means "detect". */
  requestedExposure: Map<string, ExposureLevel>
  /** Git platform checks by scan id (scans started by GitHub, GitLab or Bitbucket). */
  platformChecks: Map<string, PlatformCheck>
  policies: GovernancePolicy[]
  aiEnabled: boolean
  aiAnalyses: Map<string, AIAnalysis>
  /** Finding history (status changes, owner changes, notes). */
  events: FindingEvent[]
  nextId: number
}

function createDb(): MockDb {
  return {
    targets: seedTargets(),
    findings: seedFindings(),
    scans: seedScans(),
    rules: [],
    apiKeys: [],
    webhooks: [],
    scanPolls: new Map(),
    requestedExposure: new Map(),
    platformChecks: new Map(),
    policies: [],
    aiEnabled: false,
    aiAnalyses: new Map(),
    events: seedEvents(),
    nextId: 100,
  }
}

export const db: MockDb = createDb()

/** Restore the seed data (called between tests). */
export function resetMockDb(): void {
  Object.assign(db, createDb())
}

export function nextUuid(prefix: '2' | '3' | '4'): string {
  db.nextId += 1
  return `${prefix}0000000-0000-4000-8000-${String(db.nextId).padStart(12, '0')}`
}

/** What GET /settings returns in mock mode: a development server. */
export const MOCK_SERVER_SETTINGS: ServerSettings = {
  environment: 'development',
  production: false,
  sections: [
    {
      title: 'General',
      items: [
        { name: 'ENVIRONMENT', label: 'Environment', value: 'development', secret: false },
        { name: 'LOG_FORMAT', label: 'Log format', value: 'text', secret: false },
        {
          name: 'DATABASE_URL',
          label: 'Database',
          value: 'postgresql+psycopg2://postgres:***@db:5432/sentinel',
          secret: false,
        },
      ],
    },
    {
      title: 'Authentication',
      items: [
        {
          name: 'JWT_SECRET_KEY',
          label: 'Token signing secret (not the development default)',
          value: false,
          secret: true,
        },
        {
          name: 'SELF_REGISTRATION_ENABLED',
          label: 'Self-registration',
          value: true,
          secret: false,
        },
        {
          name: 'ACCESS_TOKEN_EXPIRE_SECONDS',
          label: 'Session length (seconds)',
          value: 3600,
          secret: false,
        },
      ],
    },
    {
      title: 'Scans',
      items: [
        {
          name: 'SCAN_REMOTE_ALLOWED_HOSTS',
          label: 'Remote hosts',
          value: ['github.com', 'gitlab.com', 'bitbucket.org'],
          secret: false,
        },
        { name: 'SCAN_ALLOWED_BASE_DIRS', label: 'Local directories', value: [], secret: false },
        { name: 'SCAN_WORK_DIR', label: 'Clone directory', value: null, secret: false },
        {
          name: 'SCAN_REMOTE_TOKEN',
          label: 'Token for private repositories',
          value: true,
          secret: true,
        },
      ],
    },
  ],
}
