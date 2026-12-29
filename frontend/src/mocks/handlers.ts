/**
 * Mock Service Worker handlers for every backend endpoint the frontend uses. They mirror
 * the real API's status codes and error shapes (see backend/app/api/v1) so the UI can be
 * built and tested without a running backend.
 *
 * Paths start with `*` so they match regardless of VITE_API_BASE_URL.
 */
import { http, HttpResponse } from 'msw'

import type {
  AIAnalysis,
  ApiKeyCreateRequest,
  ApiKeyCreated,
  DetectionRule,
  Finding,
  FindingEvent,
  FindingEventList,
  FindingList,
  FindingNoteCreate,
  FindingOwnerUpdate,
  FindingStatusUpdate,
  FindingSummary,
  FindingTrendDay,
  LoginRequest,
  RegisterRequest,
  Remediation,
  RepositoryTarget,
  Role,
  RuleCreateRequest,
  RuleUpdateRequest,
  Scan,
  ScanCreateRequest,
  ScanList,
  ScanStatus,
  TargetList,
  GovernancePolicy,
  GovernanceReport,
  InviteAcceptRequest,
  InviteCreateRequest,
  PasswordChangeRequest,
  PolicyCreateRequest,
  PolicyKind,
  PolicyReport,
  PolicyUpdateRequest,
  Token,
  ValidationErrorResponse,
  WebhookCreateRequest,
  WebhookCreated,
  WebhookUpdateRequest,
} from '../api/types.ts'
import { COMMENT_MAX_LENGTH, NOTE_MAX_LENGTH, OWNER_MAX_LENGTH } from '../findings/limits.ts'
import {
  acceptMockInvite,
  changeMockPassword,
  changeMockRole,
  createMockInvite,
  findAccount,
  findMockInvite,
  hasPermission,
  issueToken,
  MOCK_TEAM,
  MOCK_TOKEN_EXPIRES_IN,
  mockInvites,
  registerMockAccount,
  removeMockAccount,
  requiredPermission,
  teammates,
  userForRequest,
  withdrawMockInvite,
} from './auth.ts'
import {
  validateBranch,
  parseAwsUrl,
  parseClusterUrl,
  validateRepositoryLocation,
  validateTargetId,
} from '../targets/validation.ts'
import { db, MOCK_SERVER_SETTINGS, nextUuid, SAME_VALUE_GROUPS } from './data.ts'
import { ALLOWED_TRANSITIONS } from './lifecycle.ts'

const MAX_LIMIT = 200
const PROVIDERS = new Set(['github', 'gitlab', 'bitbucket', 'generic_git', 'kubernetes', 'aws'])
/** Scanners registered by the backend (backend/app/scans/configuration.py). */
const KNOWN_SCANNERS = new Set(['git'])
const EXPOSURES = new Set(['local', 'internal', 'public'])
/** Polls after which a newly started mock scan reports running, then completed. */
function isFindingStatus(value: unknown): value is Finding['status'] {
  return typeof value === 'string' && Object.hasOwn(ALLOWED_TRANSITIONS, value)
}
const RUNNING_AFTER_POLLS = 1
const COMPLETED_AFTER_POLLS = 2

type Loc = (string | number)[]

function validationError(errors: { loc: Loc; msg: string; type?: string }[]) {
  const body: ValidationErrorResponse = {
    detail: errors.map(({ loc, msg, type = 'value_error' }) => ({ loc, msg, type })),
  }
  return HttpResponse.json(body, { status: 422 })
}

/** The backend's static webhook URL checks (backend/app/webhooks/delivery.py), simplified. */
function mockWebhookUrlError(raw: string): string | null {
  let url: URL
  try {
    url = new URL(raw.trim())
  } catch {
    return 'webhook URL is not a valid URL'
  }
  if (url.protocol !== 'https:') return 'webhook URL must use https'
  const host = url.hostname
  if (/^(127\.|10\.|192\.168\.|169\.254\.)|^\[/.test(host) || host === 'localhost') {
    return 'webhook host must not be a local or private network address'
  }
  if (!host.includes('.'))
    return 'webhook host must be a public host name, not a local network name'
  return null
}

function detail(status: number, message: string) {
  return HttpResponse.json({ detail: message }, { status })
}

/** Parse limit/offset the way FastAPI does, returning a 422 response on invalid input. */
function pagination(url: URL) {
  const limit = Number(url.searchParams.get('limit') ?? 50)
  const offset = Number(url.searchParams.get('offset') ?? 0)
  const errors: { loc: Loc; msg: string }[] = []
  if (!Number.isInteger(limit) || limit < 1 || limit > MAX_LIMIT) {
    errors.push({
      loc: ['query', 'limit'],
      msg: `Input should be between 1 and ${String(MAX_LIMIT)}`,
    })
  }
  if (!Number.isInteger(offset) || offset < 0) {
    errors.push({ loc: ['query', 'offset'], msg: 'Input should be greater than or equal to 0' })
  }
  return { limit, offset, error: errors.length > 0 ? validationError(errors) : null }
}

/** What exposure analysis would conclude for a target, as the backend does. */
function assessExposure(scan: ScanStatus): Partial<ScanStatus> {
  const requested = db.requestedExposure.get(scan.scan_id)
  if (requested !== undefined) {
    return {
      exposure: requested,
      exposure_source: 'requested',
      exposure_reason: 'Set when the scan was started.',
    }
  }
  const target = db.targets.find((t) => t.id === scan.target_id)
  if (target?.url.startsWith('/')) {
    return {
      exposure: 'local',
      exposure_source: 'detected',
      exposure_reason: "The repository is on the Sentinel server's filesystem.",
    }
  }
  if (target?.provider === 'github') {
    return {
      exposure: 'public',
      exposure_source: 'detected',
      exposure_reason: 'GitHub shows the repository publicly: anyone can read it.',
    }
  }
  return {
    exposure: 'internal',
    exposure_source: 'default',
    exposure_reason: 'Could not determine who can read the repository; assuming internal.',
  }
}

const RECOMMENDED_POLICIES: [string, PolicyKind, Record<string, unknown>][] = [
  ['Critical findings fixed within 2 days', 'remediation_sla', { severity: 'critical', days: 2 }],
  ['High findings fixed within 7 days', 'remediation_sla', { severity: 'high', days: 7 }],
  ['Findings owned within 2 days', 'ownership_required', { days: 2 }],
  ['No live credentials', 'no_active_credentials', {}],
  ['No secret reused across sources', 'no_reused_credentials', { across: 'sources' }],
]

function describePolicy(kind: PolicyKind, params: Record<string, unknown>): string {
  const days = Number(params.days ?? 0)
  if (kind === 'remediation_sla') {
    return `Open findings of ${String(params.severity)} severity or above are fixed within ${String(days)} days.`
  }
  if (kind === 'ownership_required')
    return `Every open finding has an owner within ${String(days)} days.`
  if (kind === 'no_active_credentials') {
    return 'No open finding is a credential its provider still accepts.'
  }
  return 'The same secret value is not open in more than one source (Git, Kubernetes, cloud, CI/CD).'
}

function mockPolicy(
  name: string,
  kind: PolicyKind,
  params: Record<string, unknown>,
  sources: GovernancePolicy['sources'],
): GovernancePolicy {
  return {
    id: nextUuid('4'),
    name,
    kind,
    params,
    sources,
    enabled: true,
    description: describePolicy(kind, params),
  }
}

const SEVERITY_RANK = { low: 0, medium: 1, high: 2, critical: 3 } as const

/** A simplified version of backend/app/governance/policies.py over the mock findings. */
function evaluatePolicy(policy: GovernancePolicy): PolicyReport {
  const now = Date.now()
  const ageDays = (finding: Finding) => (now - Date.parse(finding.created_at)) / 86_400_000
  const inScope = db.findings.filter(
    (finding) =>
      (finding.status === 'discovered' || finding.status === 'confirmed') &&
      (policy.sources.length === 0 || policy.sources.includes(finding.source)),
  )
  const params = policy.params
  const violates = (finding: Finding): boolean => {
    if (policy.kind === 'remediation_sla') {
      const severity = String(params.severity) as keyof typeof SEVERITY_RANK
      return (
        SEVERITY_RANK[finding.severity] >= SEVERITY_RANK[severity] &&
        ageDays(finding) > Number(params.days)
      )
    }
    if (policy.kind === 'ownership_required') {
      return finding.owner === null && ageDays(finding) >= Number(params.days)
    }
    if (policy.kind === 'no_active_credentials') return finding.liveness === 'active'
    return false
  }
  const violating = inScope.filter(violates)
  const sources = [...new Set(inScope.map((finding) => finding.source))].sort()
  return {
    policy,
    compliant: violating.length === 0,
    in_scope: inScope.length,
    violations: violating.length,
    by_source: sources.map((source) => ({
      source,
      in_scope: inScope.filter((finding) => finding.source === source).length,
      violations: violating.filter((finding) => finding.source === source).length,
    })),
    sample: violating.slice(0, 20).map((finding) => ({
      id: finding.id,
      source: finding.source,
      repository: finding.repository,
      file_path: finding.file_path,
      line_number: finding.line_number,
      severity: finding.severity,
      owner: finding.owner,
      created_at: finding.created_at,
    })),
  }
}

/** URL checks by provider: kubernetes://<context> for clusters, Git locations otherwise. */
function locationError(provider: string, url: string): string | undefined {
  if (provider === 'kubernetes') {
    return parseClusterUrl(url).context === ''
      ? 'Kubernetes targets need a kubernetes://<context> URL'
      : undefined
  }
  if (provider === 'aws') {
    return parseAwsUrl(url).profile === '' ? 'AWS targets need an aws://<profile> URL' : undefined
  }
  if (url.startsWith('aws://')) return 'only AWS targets may use an aws:// URL'
  if (url.startsWith('kubernetes://')) return 'only Kubernetes targets may use a kubernetes:// URL'
  return validateRepositoryLocation(url)
}

function advanceScan(scan: ScanStatus): ScanStatus {
  if (scan.status !== 'pending' && scan.status !== 'running') return scan
  const polls = (db.scanPolls.get(scan.scan_id) ?? 0) + 1
  db.scanPolls.set(scan.scan_id, polls)
  const now = new Date().toISOString()
  if (polls >= COMPLETED_AFTER_POLLS) {
    const count = db.findings.filter((f) => f.repository === scan.target_id).length
    Object.assign(scan, { status: 'completed', completed_at: now, finding_count: count })
  } else if (polls >= RUNNING_AFTER_POLLS) {
    Object.assign(scan, {
      status: 'running',
      started_at: scan.started_at ?? now,
      ...assessExposure(scan),
    })
  }
  return scan
}

// Findings: status changes, history, owner and notes

function recordEvent(
  finding: Finding,
  fields: Partial<FindingEvent> & Pick<FindingEvent, 'type'>,
): FindingEvent {
  const event: FindingEvent = {
    id: nextUuid('4'),
    finding_id: finding.id,
    actor: 'system',
    comment: null,
    from_status: null,
    to_status: null,
    from_owner: null,
    to_owner: null,
    from_verification: null,
    to_verification: null,
    created_at: new Date().toISOString(),
    ...fields,
  }
  db.events.push(event)
  return event
}

function findFinding(id: unknown): Finding | undefined {
  return db.findings.find((f) => f.id === id)
}

function optionalText(value: unknown): string | null {
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : null
}

const findingDetailHandlers = [
  // Registered before /findings/:findingId so "summary" is not treated as an id.
  http.get('*/api/v1/findings/summary', ({ request }) => {
    const targetId = new URL(request.url).searchParams.get('target_id')
    const findings =
      targetId === null ? db.findings : db.findings.filter((f) => f.repository === targetId)
    // Like the backend, every severity and status is present, even when its count is 0.
    const bySeverity: Record<string, number> = { critical: 0, high: 0, medium: 0, low: 0 }
    const byStatus: Record<string, number> = Object.fromEntries(
      Object.keys(ALLOWED_TRANSITIONS).map((status) => [status, 0]),
    )
    const byTarget = new Map<string, number>()
    for (const finding of findings) {
      bySeverity[finding.severity] = (bySeverity[finding.severity] ?? 0) + 1
      byStatus[finding.status] = (byStatus[finding.status] ?? 0) + 1
      byTarget.set(finding.repository, (byTarget.get(finding.repository) ?? 0) + 1)
    }
    const body: FindingSummary = {
      total: findings.length,
      by_severity: bySeverity,
      by_status: byStatus,
      by_target: [...byTarget].map(([target_id, count]) => ({ target_id, count })),
    }
    return HttpResponse.json(body)
  }),

  // Same reconstruction as the backend (#146): today's open count, walked back by day.
  http.get('*/api/v1/findings/trends', ({ request }) => {
    const days = Number(new URL(request.url).searchParams.get('days') ?? '30')
    if (!Number.isInteger(days) || days < 7 || days > 365) {
      return validationError([{ loc: ['query', 'days'], msg: 'Input should be between 7 and 365' }])
    }
    const isOpen = (status: string | null | undefined) =>
      status === 'discovered' || status === 'confirmed'
    const isResolved = (status: string | null | undefined) =>
      status === 'remediated' || status === 'false_positive'
    const dayOf = (iso: string) => iso.slice(0, 10)
    const today = new Date()
    const dates = Array.from({ length: days }, (_, index) => {
      const date = new Date(today)
      date.setUTCDate(today.getUTCDate() - (days - 1 - index))
      return date.toISOString().slice(0, 10)
    })
    const rows = new Map<string, FindingTrendDay & { delta: number }>(
      dates.map((date) => [date, { date, opened: 0, resolved: 0, reopened: 0, open: 0, delta: 0 }]),
    )
    for (const finding of db.findings) {
      const row = rows.get(dayOf(finding.created_at))
      if (row) {
        row.opened += 1
        row.delta += 1
      }
    }
    for (const event of db.events) {
      const row = rows.get(dayOf(event.created_at))
      if (!row || event.to_status == null) continue
      if (isOpen(event.from_status) && isResolved(event.to_status)) row.resolved += 1
      if (isResolved(event.from_status) && isOpen(event.to_status)) row.reopened += 1
      if (isOpen(event.from_status) !== isOpen(event.to_status)) {
        row.delta += isOpen(event.to_status) ? 1 : -1
      }
    }
    let open = db.findings.filter((finding) => isOpen(finding.status)).length
    for (const date of [...dates].reverse()) {
      const row = rows.get(date)
      if (!row) continue
      row.open = Math.max(open, 0)
      open -= row.delta
    }
    return HttpResponse.json({
      days: dates.map((date) => {
        const row = rows.get(date)
        return {
          date,
          opened: row?.opened ?? 0,
          resolved: row?.resolved ?? 0,
          reopened: row?.reopened ?? 0,
          open: row?.open ?? 0,
        }
      }),
    })
  }),

  // CSV export (#148): the list filters, every page, formula-like values neutralized.
  http.get('*/api/v1/findings/export', ({ request }) => {
    const query = new URL(request.url).searchParams
    const text = query.get('q')?.toLowerCase()
    const matching = db.findings.filter(
      (f) =>
        (query.get('severity') === null || f.severity === query.get('severity')) &&
        (query.get('status') === null || f.status === query.get('status')) &&
        (query.get('repository') === null || f.repository === query.get('repository')) &&
        (text === undefined ||
          [f.repository, f.file_path, f.owner].some((v) => v?.toLowerCase().includes(text))),
    )
    const cell = (value: string | number | null | undefined) => {
      const raw = value == null ? '' : String(value)
      const safe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw
      return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe
    }
    const columns = ['id', 'severity', 'status', 'repository', 'file_path', 'owner'] as const
    const lines = [
      columns.join(','),
      ...matching.map((f) => columns.map((column) => cell(f[column])).join(',')),
    ]
    return new HttpResponse(`${lines.join('\r\n')}\r\n`, {
      headers: {
        'Content-Type': 'text/csv; charset=utf-8',
        'Content-Disposition': 'attachment; filename="sentinel-findings-20261207.csv"',
        'X-Total-Count': String(matching.length),
        'X-Truncated': 'false',
      },
    })
  }),

  http.get('*/api/v1/findings/:findingId', ({ params }) => {
    const finding = findFinding(params.findingId)
    return finding ? HttpResponse.json(finding) : detail(404, 'Finding not found')
  }),

  http.get('*/api/v1/findings/ai-analysis/status', () =>
    HttpResponse.json({ enabled: db.aiEnabled, provider: 'Claude', model: 'claude-opus-5-5' }),
  ),

  http.get('*/api/v1/findings/:findingId/ai-analysis', ({ params }) => {
    const analysis = db.aiAnalyses.get(String(params.findingId))
    return analysis ? HttpResponse.json(analysis) : detail(404, 'No AI analysis for this finding')
  }),

  http.post('*/api/v1/findings/:findingId/ai-analysis', ({ params, request }) => {
    if (!db.aiEnabled) return detail(409, 'AI analysis is turned off (AI_ANALYSIS_ENABLED)')
    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const analysis: AIAnalysis = {
      finding_id: finding.id,
      model: 'claude-opus-5-5',
      verdict: finding.file_path?.includes('example') ? 'likely_false_positive' : 'likely_real',
      priority: finding.severity,
      summary: `A ${finding.secret_type ?? 'secret'} in ${finding.file_path ?? finding.repository}.`,
      reasoning: 'Based on the file context and detection confidence.',
      remediation_steps: ['Rotate the credential', 'Move it to a secret manager'],
      requested_by: userForRequest(request)?.email ?? 'unknown',
      input_tokens: 800,
      output_tokens: 200,
      created_at: new Date().toISOString(),
    }
    db.aiAnalyses.set(finding.id, analysis)
    return HttpResponse.json(analysis, { status: 201 })
  }),

  http.get('*/api/v1/findings/:findingId/related', ({ params }) => {
    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const seed = (id: string) => Number(id.slice(-12))
    const group = SAME_VALUE_GROUPS.find((numbers) => numbers.includes(seed(finding.id))) ?? []
    const items = db.findings.filter(
      (item) => item.id !== finding.id && group.includes(seed(item.id)),
    )
    return HttpResponse.json({ items, total: items.length })
  }),

  http.get('*/api/v1/findings/:findingId/remediation', ({ params }) => {
    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const body: Remediation = {
      finding_id: finding.id,
      secret_type: finding.secret_type ?? 'unknown',
      title: 'Rotate the credential',
      summary: 'A credential in the code is readable by everyone with repository access.',
      steps:
        finding.status === 'remediated'
          ? ['This finding is remediated. A rescan confirms it is gone from the current code.']
          : [
              'Revoke or rotate the credential where it was issued.',
              "Check the system's logs for use of the old credential.",
              'Remove the value from the code and load it at runtime instead.',
              'Rewrite the Git history if the repository is shared.',
            ],
    }
    return HttpResponse.json(body)
  }),

  http.get('*/api/v1/findings/:findingId/events', ({ params }) => {
    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const body: FindingEventList = {
      items: db.events
        .filter((e) => e.finding_id === finding.id)
        .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id.localeCompare(a.id)),
    }
    return HttpResponse.json(body)
  }),

  http.patch('*/api/v1/findings/:findingId/status', async ({ params, request }) => {
    const input = (await request.json()) as Partial<FindingStatusUpdate>
    const errors: { loc: Loc; msg: string }[] = []
    if (!isFindingStatus(input.status)) {
      errors.push({ loc: ['body', 'status'], msg: 'Input should be a valid finding status' })
    }
    const comment = optionalText(input.comment)
    if (comment !== null && comment.length > COMMENT_MAX_LENGTH) {
      errors.push({
        loc: ['body', 'comment'],
        msg: `String should have at most ${String(COMMENT_MAX_LENGTH)} characters`,
      })
    }
    if (errors.length > 0) return validationError(errors)

    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const next = input.status
    if (!isFindingStatus(next)) return validationError([])
    if (!ALLOWED_TRANSITIONS[finding.status].includes(next)) {
      return detail(409, `Cannot change status from ${finding.status} to ${next}`)
    }

    recordEvent(finding, {
      type: 'status_changed',
      from_status: finding.status,
      to_status: next,
      from_verification: finding.verification_status,
      comment,
    })
    // allowed_transitions is read-only in the API type (computed by the backend).
    // A manual status change clears what rescans found, as in the backend.
    Object.assign(finding, {
      status: next,
      verification_status: null,
      verification_scan_id: null,
      verification_updated_at: null,
      allowed_transitions: [...ALLOWED_TRANSITIONS[next]],
      updated_at: new Date().toISOString(),
    })
    return HttpResponse.json(finding)
  }),

  http.patch('*/api/v1/findings/:findingId/owner', async ({ params, request }) => {
    const input = (await request.json()) as Partial<FindingOwnerUpdate>
    if (input.owner !== null && typeof input.owner !== 'string') {
      return validationError([{ loc: ['body', 'owner'], msg: 'Field required' }])
    }
    const owner = optionalText(input.owner)
    if (owner !== null && owner.length > OWNER_MAX_LENGTH) {
      return validationError([
        {
          loc: ['body', 'owner'],
          msg: `String should have at most ${String(OWNER_MAX_LENGTH)} characters`,
        },
      ])
    }

    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    const previous = finding.owner
    if (previous !== owner) {
      finding.owner = owner
      recordEvent(finding, { type: 'owner_changed', from_owner: previous, to_owner: owner })
      finding.updated_at = new Date().toISOString()
    }
    return HttpResponse.json(finding)
  }),

  http.post('*/api/v1/findings/:findingId/notes', async ({ params, request }) => {
    const input = (await request.json()) as Partial<FindingNoteCreate>
    const note = optionalText(input.note)
    if (note === null) {
      return validationError([
        { loc: ['body', 'note'], msg: 'String should have at least 1 character' },
      ])
    }
    if (note.length > NOTE_MAX_LENGTH) {
      return validationError([
        {
          loc: ['body', 'note'],
          msg: `String should have at most ${String(NOTE_MAX_LENGTH)} characters`,
        },
      ])
    }

    const finding = findFinding(params.findingId)
    if (!finding) return detail(404, 'Finding not found')
    return HttpResponse.json(recordEvent(finding, { type: 'note_added', comment: note }), {
      status: 201,
    })
  }),
]

// Authentication

const INVITE_GONE = 'This invitation was already used, withdrawn or has expired; ask for a new one'

const authHandlers = [
  /**
   * Runs before every other handler: answers 401/403 like the backend's auth dependencies,
   * otherwise returns nothing so the request continues to the endpoint handler.
   */
  http.all('*/api/v1/*', ({ request }) => {
    const required = requiredPermission(request.method, new URL(request.url).pathname)
    if (required === null) return undefined
    if (!request.headers.has('Authorization')) {
      return HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 })
    }
    const user = userForRequest(request)
    if (user === null) {
      return HttpResponse.json(
        { detail: 'Invalid or expired authentication token' },
        { status: 401 },
      )
    }
    if (required !== 'authenticated' && !hasPermission(user, required)) {
      return detail(403, 'Insufficient permissions')
    }
    return undefined
  }),

  http.post('*/api/v1/auth/login', async ({ request }) => {
    const input = (await request.json()) as Partial<LoginRequest>
    const errors: { loc: Loc; msg: string }[] = []
    if (typeof input.email !== 'string' || input.email.trim().length < 3) {
      errors.push({ loc: ['body', 'email'], msg: 'String should have at least 3 characters' })
    }
    if (typeof input.password !== 'string' || input.password === '') {
      errors.push({ loc: ['body', 'password'], msg: 'String should have at least 1 character' })
    }
    if (errors.length > 0) return validationError(errors)

    const account = findAccount((input.email ?? '').trim().toLowerCase())
    if (!account || account.password !== input.password) {
      return HttpResponse.json({ detail: 'Invalid email or password' }, { status: 401 })
    }
    const kind = account.user.workspace.kind
    if (input.account_type != null && input.account_type !== kind) {
      const label = kind === 'team' ? 'Team' : 'Personal'
      return detail(409, `This is a ${kind} account. Choose ${label} to log in.`)
    }
    const body: Token = {
      access_token: issueToken(account.user.email),
      token_type: 'bearer',
      expires_in: MOCK_TOKEN_EXPIRES_IN,
    }
    return HttpResponse.json(body)
  }),

  http.get('*/api/v1/auth/me', ({ request }) => HttpResponse.json(userForRequest(request))),

  http.get('*/api/v1/auth/options', () => HttpResponse.json({ self_registration: true })),

  http.post('*/api/v1/auth/me/password', async ({ request }) => {
    const user = userForRequest(request)
    const input = (await request.json()) as Partial<PasswordChangeRequest>
    const current = typeof input.current_password === 'string' ? input.current_password : ''
    const next = typeof input.new_password === 'string' ? input.new_password : ''
    if (next.length < 8) {
      return validationError([
        { loc: ['body', 'new_password'], msg: 'String should have at least 8 characters' },
      ])
    }
    const account = user === null ? undefined : findAccount(user.email)
    if (account?.password !== current) {
      return detail(400, 'Current password is incorrect')
    }
    if (next === current) return detail(400, 'The new password must differ from the current one')
    const body: Token = {
      access_token: changeMockPassword(account.user.email, next),
      token_type: 'bearer',
      expires_in: MOCK_TOKEN_EXPIRES_IN,
    }
    return HttpResponse.json(body)
  }),

  http.get('*/api/v1/settings', () => HttpResponse.json(MOCK_SERVER_SETTINGS)),

  http.get('*/api/v1/plugins', () =>
    HttpResponse.json({
      items: [
        {
          name: 'dotenv',
          kind: 'scanner',
          state: 'loaded',
          package: 'sentinel-plugin-example',
          version: '0.1.0',
          error: null,
        },
        {
          name: 'broken',
          kind: 'notifier',
          state: 'failed',
          package: 'acme-notify',
          version: '1.2.0',
          error: 'import failed (ModuleNotFoundError)',
        },
      ],
      allowed: ['broken', 'dotenv', 'ghost'],
      missing: ['ghost'],
    }),
  ),

  // Governance: policies and a simplified evaluation over the mock findings

  http.get('*/api/v1/governance/report', () => {
    const policies = db.policies
      .filter((policy) => policy.enabled)
      .map((policy) => evaluatePolicy(policy))
    const body: GovernanceReport = {
      generated_at: new Date().toISOString(),
      policy_count: policies.length,
      compliant_count: policies.filter((item) => item.compliant).length,
      policies,
    }
    return HttpResponse.json(body)
  }),

  http.get('*/api/v1/governance/policies', () => HttpResponse.json({ items: db.policies })),

  http.post('*/api/v1/governance/policies', async ({ request }) => {
    const input = (await request.json()) as PolicyCreateRequest
    const name = input.name.trim()
    if (name === '') {
      return validationError([
        { loc: ['body', 'name'], msg: 'Value error, name must not be blank' },
      ])
    }
    const days = input.params?.days
    if (typeof days === 'number' && (days < 0 || days > 365)) {
      return validationError([
        { loc: ['body', 'params', 'days'], msg: 'Input should be less than or equal to 365' },
      ])
    }
    if (db.policies.some((policy) => policy.name === name)) {
      return detail(409, 'A policy with this name exists')
    }
    const policy = mockPolicy(name, input.kind, input.params ?? {}, input.sources ?? [])
    db.policies.push(policy)
    return HttpResponse.json(policy, { status: 201 })
  }),

  http.post('*/api/v1/governance/policies/recommended', () => {
    const added = RECOMMENDED_POLICIES.filter(
      ([name]) => !db.policies.some((policy) => policy.name === name),
    ).map(([name, kind, params]) => mockPolicy(name, kind, params, []))
    db.policies.push(...added)
    return HttpResponse.json({ items: added })
  }),

  http.patch('*/api/v1/governance/policies/:policyId', async ({ params, request }) => {
    const policy = db.policies.find((item) => item.id === params.policyId)
    if (!policy) return detail(404, 'Policy not found')
    const input = (await request.json()) as PolicyUpdateRequest
    if (input.enabled != null) policy.enabled = input.enabled
    if (input.name != null) policy.name = input.name
    return HttpResponse.json(policy)
  }),

  http.delete('*/api/v1/governance/policies/:policyId', ({ params }) => {
    if (!db.policies.some((item) => item.id === params.policyId)) {
      return detail(404, 'Policy not found')
    }
    db.policies = db.policies.filter((item) => item.id !== params.policyId)
    return new HttpResponse(null, { status: 204 })
  }),

  http.get('*/api/v1/kubernetes/contexts', () =>
    HttpResponse.json({
      enabled: true,
      contexts: ['prod-cluster', 'staging-cluster'],
      current: 'prod-cluster',
      error: null,
    }),
  ),

  http.post('*/api/v1/kubernetes/targets/:targetId/check', ({ params }) => {
    const target = db.targets.find((item) => item.id === params.targetId)
    if (target?.provider !== 'kubernetes') return detail(404, 'Kubernetes target not found')
    const { context, namespaces } = parseClusterUrl(target.url)
    if (context === 'unreachable') {
      return HttpResponse.json({
        ok: false,
        server_version: null,
        namespaces: [],
        namespace_count: 0,
        error: 'could not reach the cluster (ConnectTimeoutError)',
      })
    }
    const names = namespaces === '' ? ['default', 'payments', 'web'] : namespaces.split(',')
    return HttpResponse.json({
      ok: true,
      server_version: 'v1.31.0',
      namespaces: names,
      namespace_count: names.length,
      error: null,
    })
  }),

  http.get('*/api/v1/aws/profiles', () =>
    HttpResponse.json({ enabled: true, profiles: ['default', 'sentinel'] }),
  ),

  http.post('*/api/v1/aws/targets/:targetId/check', ({ params }) => {
    const target = db.targets.find((item) => item.id === params.targetId)
    if (target?.provider !== 'aws') return detail(404, 'AWS target not found')
    const { profile, regions } = parseAwsUrl(target.url)
    if (profile === 'expired') {
      return HttpResponse.json({
        ok: false,
        account: null,
        arn: null,
        regions: [],
        bucket_count: 0,
        services: [],
        error: 'AWS refused the credentials (ExpiredToken)',
      })
    }
    const names = regions === '' ? ['us-east-1'] : regions.split(',')
    return HttpResponse.json({
      ok: true,
      account: '123456789012',
      arn: 'arn:aws:iam::123456789012:user/sentinel-scanner',
      regions: names,
      bucket_count: 3,
      services: [
        { name: 'IAM', ok: false },
        ...names.map((name) => ({ name: `Secrets Manager (${name})`, ok: true })),
        { name: 'S3', ok: true },
      ],
      error: null,
    })
  }),

  http.post('*/api/v1/auth/register', async ({ request }) => {
    const input = (await request.json()) as Partial<RegisterRequest>
    const email = typeof input.email === 'string' ? input.email.trim().toLowerCase() : ''
    const password = typeof input.password === 'string' ? input.password : ''
    const errors: { loc: Loc; msg: string }[] = []
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      errors.push({ loc: ['body', 'email'], msg: 'Value error, Invalid email address' })
    }
    if (password.length < 8) {
      errors.push({ loc: ['body', 'password'], msg: 'String should have at least 8 characters' })
    }
    if (errors.length > 0) return validationError(errors)

    const user = registerMockAccount(
      email,
      password,
      input.account_type ?? 'personal',
      input.team_name?.trim() ?? '',
    )
    if (user === null) return detail(409, 'An account with this email already exists')
    return HttpResponse.json(user, { status: 201 })
  }),

  // Team: people and invitations. Only the team's owner gets here (see requiredPermission).

  http.get('*/api/v1/users', ({ request }) =>
    HttpResponse.json({ items: teammates(userForRequest(request)?.workspace.id ?? '') }),
  ),

  http.patch('*/api/v1/users/:userId/role', async ({ params, request }) => {
    const owner = userForRequest(request)
    if (params.userId === owner?.id) return detail(409, 'You cannot change your own role')
    const user = teammates(owner?.workspace.id ?? '').find((item) => item.id === params.userId)
    if (user === undefined) return detail(404, 'User not found')
    const { role } = (await request.json()) as { role: Role }
    return HttpResponse.json(changeMockRole(user, role))
  }),

  http.delete('*/api/v1/users/:userId', ({ params, request }) => {
    const owner = userForRequest(request)
    if (params.userId === owner?.id) return detail(409, 'You cannot remove yourself')
    const user = teammates(owner?.workspace.id ?? '').find((item) => item.id === params.userId)
    if (user === undefined) return detail(404, 'User not found')
    removeMockAccount(user.email)
    return new HttpResponse(null, { status: 204 })
  }),

  http.get('*/api/v1/invites', () => HttpResponse.json({ items: mockInvites() })),

  http.post('*/api/v1/invites', async ({ request }) => {
    const input = (await request.json()) as InviteCreateRequest
    const email = input.email.trim().toLowerCase()
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      return validationError([
        { loc: ['body', 'email'], msg: 'Value error, Invalid email address' },
      ])
    }
    if (findAccount(email) !== undefined) {
      return detail(409, 'This email already has an account; use another email')
    }
    return HttpResponse.json(createMockInvite(email, input.role), { status: 201 })
  }),

  http.delete('*/api/v1/invites/:inviteId', ({ params }) =>
    withdrawMockInvite(String(params.inviteId))
      ? new HttpResponse(null, { status: 204 })
      : detail(404, 'Invitation not found'),
  ),

  http.post('*/api/v1/auth/invites/lookup', async ({ request }) => {
    const { token } = (await request.json()) as { token: string }
    const invite = findMockInvite(token)
    if (invite === undefined) return detail(404, INVITE_GONE)
    return HttpResponse.json({ team: MOCK_TEAM.name, email: invite.email, role: invite.role })
  }),

  http.post('*/api/v1/auth/invites/accept', async ({ request }) => {
    const { token, password } = (await request.json()) as InviteAcceptRequest
    const invite = findMockInvite(token)
    if (invite === undefined) return detail(404, INVITE_GONE)
    const user = acceptMockInvite(token, invite, password)
    if (user === null) return detail(409, 'An account with this email already exists')
    return HttpResponse.json(user, { status: 201 })
  }),
]

export const handlers = [
  ...authHandlers,
  ...findingDetailHandlers,

  http.get('*/health', () => HttpResponse.json({ status: 'ok', database: 'connected' })),

  http.get('*/api/v1/version', () => HttpResponse.json({ api_version: 'v1' })),

  // Findings

  http.get('*/api/v1/findings', ({ request }) => {
    const url = new URL(request.url)
    const { limit, offset, error } = pagination(url)
    if (error) return error

    const filters = ['severity', 'status', 'source', 'repository'] as const
    // The response has no secret type, so the mock searches the other fields only.
    const query = url.searchParams.get('q')?.trim().toLowerCase() ?? ''
    const matches = (finding: Finding) =>
      query === '' ||
      [finding.repository, finding.file_path, finding.owner].some((field) =>
        field?.toLowerCase().includes(query),
      )
    const items = db.findings
      .filter(
        (finding) =>
          matches(finding) &&
          filters.every((key) => {
            const value = url.searchParams.get(key)
            return value === null || finding[key] === value
          }),
      )
      .sort((a, b) => b.created_at.localeCompare(a.created_at))

    const body: FindingList = {
      items: items.slice(offset, offset + limit),
      total: items.length,
      limit,
      offset,
    }
    return HttpResponse.json(body)
  }),

  // Targets

  http.get('*/api/v1/targets', () => {
    const body: TargetList = { items: [...db.targets].sort((a, b) => a.id.localeCompare(b.id)) }
    return HttpResponse.json(body)
  }),

  http.post('*/api/v1/targets', async ({ request }) => {
    const input = (await request.json()) as Record<string, unknown>
    const text = (key: string) => (typeof input[key] === 'string' ? input[key].trim() : '')
    const errors: { loc: Loc; msg: string }[] = []
    const add = (field: string, message: string | undefined) => {
      if (message !== undefined)
        errors.push({ loc: ['body', field], msg: `Value error, ${message}` })
    }
    add('id', validateTargetId(text('id')))
    if (!PROVIDERS.has(text('provider'))) {
      errors.push({ loc: ['body', 'provider'], msg: 'Input should be a supported provider' })
    }
    add('url', locationError(text('provider'), text('url')))
    if (input.default_branch !== undefined && input.default_branch !== null) {
      add(
        'default_branch',
        validateBranch(text('default_branch')) ??
          (text('default_branch') === '' ? 'default branch must not be empty' : undefined),
      )
    }
    const extra = Object.keys(input).filter(
      (key) => !['id', 'provider', 'url', 'default_branch'].includes(key),
    )
    for (const key of extra)
      errors.push({ loc: ['body', key], msg: 'Extra inputs are not permitted' })
    if (errors.length > 0) return validationError(errors)

    const created: RepositoryTarget = {
      id: text('id'),
      provider: text('provider') as RepositoryTarget['provider'],
      url: text('url'),
      default_branch: text('default_branch') === '' ? null : text('default_branch'),
    }
    if (db.targets.some((t) => t.id === created.id)) return detail(409, 'Target already exists')
    db.targets.push(created)
    return HttpResponse.json(created, {
      status: 201,
      headers: { Location: `/api/v1/targets/${created.id}` },
    })
  }),

  http.get('*/api/v1/targets/:targetId', ({ params }) => {
    const target = db.targets.find((t) => t.id === params.targetId)
    return target ? HttpResponse.json(target) : detail(404, 'Target not found')
  }),

  http.patch('*/api/v1/targets/:targetId', async ({ params, request }) => {
    const target = db.targets.find((t) => t.id === params.targetId)
    if (!target) return detail(404, 'Target not found')
    const input = (await request.json()) as Record<string, unknown>
    const text = (key: string) => (typeof input[key] === 'string' ? input[key].trim() : '')
    const errors: { loc: Loc; msg: string }[] = []
    for (const key of Object.keys(input)) {
      if (!['provider', 'url', 'default_branch'].includes(key)) {
        errors.push({ loc: ['body', key], msg: 'Extra inputs are not permitted' })
      }
    }
    if (input.provider != null && !PROVIDERS.has(text('provider'))) {
      errors.push({ loc: ['body', 'provider'], msg: 'Input should be a supported provider' })
    }
    const urlError =
      input.url == null ? undefined : locationError(text('provider') || 'github', text('url'))
    if (urlError !== undefined) {
      errors.push({ loc: ['body', 'url'], msg: `Value error, ${urlError}` })
    }
    const branchError =
      input.default_branch == null ? undefined : validateBranch(text('default_branch'))
    if (branchError !== undefined) {
      errors.push({ loc: ['body', 'default_branch'], msg: `Value error, ${branchError}` })
    }
    if (errors.length > 0) return validationError(errors)

    if (input.provider != null) target.provider = text('provider') as RepositoryTarget['provider']
    if (input.url != null) target.url = text('url')
    if ('default_branch' in input) {
      target.default_branch = text('default_branch') === '' ? null : text('default_branch')
    }
    return HttpResponse.json(target)
  }),

  http.delete('*/api/v1/targets/:targetId', ({ params }) => {
    const target = db.targets.find((t) => t.id === params.targetId)
    if (!target) return detail(404, 'Target not found')
    const targetId = target.id
    const busy = db.scans.some(
      (s) => s.target_id === targetId && (s.status === 'pending' || s.status === 'running'),
    )
    if (busy) {
      return detail(409, 'Target has a pending or running scan; cancel it or wait for it to finish')
    }
    db.targets = db.targets.filter((t) => t.id !== targetId)
    db.scans = db.scans.filter((s) => s.target_id !== targetId)
    return new HttpResponse(null, { status: 204 })
  }),

  // Detection rules (#136)

  http.get('*/api/v1/rules', () =>
    HttpResponse.json({ items: [...db.rules].sort((a, b) => a.id.localeCompare(b.id)) }),
  ),

  http.post('*/api/v1/rules', async ({ request }) => {
    const input = (await request.json()) as RuleCreateRequest
    const errors: { loc: Loc; msg: string }[] = []
    if (!/^[a-z0-9][a-z0-9-]{1,63}$/.test(input.id)) {
      errors.push({ loc: ['body', 'id'], msg: 'Value error, rule id must be lowercase' })
    }
    if (input.regex.trim() === '' || input.regex.includes('(?=')) {
      errors.push({ loc: ['body', 'regex'], msg: 'Value error, invalid regex' })
    }
    if (errors.length > 0) return validationError(errors)
    if (db.rules.some((rule) => rule.id === input.id)) {
      return detail(409, 'A rule with this id exists')
    }
    const now = new Date().toISOString()
    const rule: DetectionRule = {
      id: input.id,
      description: input.description,
      regex: input.regex,
      keywords: input.keywords ?? [],
      entropy: input.entropy ?? null,
      enabled: input.enabled,
      created_at: now,
      updated_at: now,
    }
    db.rules.push(rule)
    return HttpResponse.json(rule, { status: 201 })
  }),

  http.patch('*/api/v1/rules/:ruleId', async ({ params, request }) => {
    const rule = db.rules.find((item) => item.id === params.ruleId)
    if (!rule) return detail(404, 'Rule not found')
    const changes = (await request.json()) as RuleUpdateRequest
    if (typeof changes.enabled === 'boolean') rule.enabled = changes.enabled
    if (typeof changes.description === 'string') rule.description = changes.description
    rule.updated_at = new Date().toISOString()
    return HttpResponse.json(rule)
  }),

  http.delete('*/api/v1/rules/:ruleId', ({ params }) => {
    if (!db.rules.some((item) => item.id === params.ruleId)) return detail(404, 'Rule not found')
    db.rules = db.rules.filter((item) => item.id !== params.ruleId)
    return new HttpResponse(null, { status: 204 })
  }),

  // API keys (#144): each user sees and revokes only their own

  http.get('*/api/v1/api-keys', ({ request }) => {
    const owner = userForRequest(request)?.email
    const items = db.apiKeys
      .filter((item) => item.owner === owner)
      .sort((a, b) => b.created_at.localeCompare(a.created_at))
      .map((item) => ({
        id: item.id,
        name: item.name,
        prefix: item.prefix,
        created_at: item.created_at,
        expires_at: item.expires_at,
        last_used_at: item.last_used_at,
      }))
    return HttpResponse.json({ items })
  }),

  http.post('*/api/v1/api-keys', async ({ request }) => {
    const owner = userForRequest(request)?.email ?? ''
    const input = (await request.json()) as ApiKeyCreateRequest
    const errors: { loc: Loc; msg: string }[] = []
    if (input.name.trim() === '') {
      errors.push({ loc: ['body', 'name'], msg: 'Value error, name must not be blank' })
    }
    const days = input.expires_in_days
    if (days != null && (days < 1 || days > 365)) {
      errors.push({ loc: ['body', 'expires_in_days'], msg: 'Input should be between 1 and 365' })
    }
    if (errors.length > 0) return validationError(errors)
    if (db.apiKeys.filter((item) => item.owner === owner).length >= 25) {
      return detail(409, 'You already have 25 API keys; revoke one first')
    }
    db.nextId += 1
    const key = `snt_mock${String(db.nextId).padStart(39, '0')}`
    const created: ApiKeyCreated = {
      id: nextUuid('4'),
      name: input.name.trim(),
      prefix: key.slice(0, 12),
      created_at: new Date(Date.now() + db.nextId).toISOString(),
      expires_at: days == null ? null : new Date(Date.now() + days * 86_400_000).toISOString(),
      last_used_at: null,
      key,
    }
    db.apiKeys.push({ ...created, owner })
    return HttpResponse.json(created, { status: 201 })
  }),

  http.delete('*/api/v1/api-keys/:keyId', ({ request, params }) => {
    const owner = userForRequest(request)?.email
    const match = db.apiKeys.find((item) => item.id === params.keyId && item.owner === owner)
    if (!match) return detail(404, 'API key not found')
    db.apiKeys = db.apiKeys.filter((item) => item !== match)
    return new HttpResponse(null, { status: 204 })
  }),

  // Webhooks (#150): admins only; URLs checked like the backend (https, public hosts)

  http.get('*/api/v1/webhooks', () =>
    HttpResponse.json({
      items: db.webhooks.map((hook) => ({
        id: hook.id,
        name: hook.name,
        url: hook.url,
        events: hook.events,
        enabled: hook.enabled,
        created_at: hook.created_at,
        last_delivery_at: hook.last_delivery_at,
        last_status_code: hook.last_status_code,
        last_error: hook.last_error,
      })),
    }),
  ),

  http.post('*/api/v1/webhooks', async ({ request }) => {
    const input = (await request.json()) as WebhookCreateRequest
    const errors: { loc: Loc; msg: string }[] = []
    if (input.name.trim() === '') {
      errors.push({ loc: ['body', 'name'], msg: 'Value error, Name must not be blank' })
    }
    const urlError = mockWebhookUrlError(input.url)
    if (urlError !== null) errors.push({ loc: ['body', 'url'], msg: `Value error, ${urlError}` })
    if (input.events.length === 0) {
      errors.push({ loc: ['body', 'events'], msg: 'List should have at least 1 item' })
    }
    if (errors.length > 0) return validationError(errors)
    const created: WebhookCreated = {
      id: nextUuid('4'),
      name: input.name.trim(),
      url: input.url.trim(),
      events: [...new Set(input.events)].sort(),
      enabled: input.enabled,
      created_at: new Date().toISOString(),
      last_delivery_at: null,
      last_status_code: null,
      last_error: null,
      secret: `whsec_mock${String(db.nextId).padStart(32, '0')}`,
    }
    db.webhooks.push({ ...created })
    return HttpResponse.json(created, { status: 201 })
  }),

  http.patch('*/api/v1/webhooks/:webhookId', async ({ params, request }) => {
    const hook = db.webhooks.find((item) => item.id === params.webhookId)
    if (!hook) return detail(404, 'Webhook not found')
    const changes = (await request.json()) as WebhookUpdateRequest
    if (typeof changes.enabled === 'boolean') hook.enabled = changes.enabled
    if (changes.events) hook.events = [...new Set(changes.events)].sort()
    return HttpResponse.json(hook)
  }),

  http.delete('*/api/v1/webhooks/:webhookId', ({ params }) => {
    if (!db.webhooks.some((item) => item.id === params.webhookId)) {
      return detail(404, 'Webhook not found')
    }
    db.webhooks = db.webhooks.filter((item) => item.id !== params.webhookId)
    return new HttpResponse(null, { status: 204 })
  }),

  // Mock receivers: hosts starting with "down." fail, everything else answers 200.
  http.post('*/api/v1/webhooks/:webhookId/test', ({ params }) => {
    const hook = db.webhooks.find((item) => item.id === params.webhookId)
    if (!hook) return detail(404, 'Webhook not found')
    const down = new URL(hook.url).hostname.startsWith('down.')
    hook.last_delivery_at = new Date().toISOString()
    hook.last_status_code = down ? 503 : 200
    hook.last_error = down ? 'the webhook responded with HTTP 503' : null
    return HttpResponse.json(hook)
  }),

  // Scans

  http.get('*/api/v1/scans', ({ request }) => {
    const url = new URL(request.url)
    const { limit, offset, error } = pagination(url)
    if (error) return error

    const targetId = url.searchParams.get('target_id')
    const status = url.searchParams.get('status')
    const items = db.scans
      .filter(
        (s) =>
          (targetId === null || s.target_id === targetId) &&
          (status === null || s.status === status),
      )
      .sort((a, b) => b.created_at.localeCompare(a.created_at))

    const body: ScanList = {
      items: items.slice(offset, offset + limit),
      total: items.length,
      limit,
      offset,
    }
    return HttpResponse.json(body)
  }),

  http.post('*/api/v1/scans', async ({ request }) => {
    const input = (await request.json()) as Partial<ScanCreateRequest>
    const errors: { loc: Loc; msg: string }[] = []
    if (typeof input.target_id !== 'string' || input.target_id === '') {
      errors.push({ loc: ['body', 'target_id'], msg: 'Field required' })
    }
    if (!Array.isArray(input.scanners) || input.scanners.length === 0) {
      errors.push({ loc: ['body', 'scanners'], msg: 'List should have at least 1 item' })
    }
    if (input.exposure != null && !EXPOSURES.has(input.exposure)) {
      errors.push({
        loc: ['body', 'exposure'],
        msg: "Input should be 'local', 'internal' or 'public'",
      })
    }
    if (errors.length > 0) return validationError(errors)

    const targetId = input.target_id ?? ''
    if (!db.targets.some((t) => t.id === targetId)) return detail(404, 'Target not found')
    const unknown = (input.scanners ?? []).filter((name) => !KNOWN_SCANNERS.has(name))
    if (unknown.length > 0) return detail(422, `unknown scanner(s): ${unknown.join(', ')}`)

    const scan: ScanStatus = {
      scan_id: nextUuid('2'),
      execution_id: nextUuid('3'),
      target_id: targetId,
      status: 'pending',
      created_at: new Date().toISOString(),
      started_at: null,
      completed_at: null,
      failed_at: null,
      cancelled_at: null,
      finding_count: 0,
      error: null,
    }
    db.scans.push(scan)
    if (input.exposure != null) db.requestedExposure.set(scan.scan_id, input.exposure)

    const body: Scan = {
      scan_id: scan.scan_id,
      execution_id: scan.execution_id,
      target_id: scan.target_id,
      status: scan.status,
    }
    return HttpResponse.json(body, {
      status: 202,
      headers: { Location: `/api/v1/scans/${scan.scan_id}` },
    })
  }),

  http.get('*/api/v1/scans/:scanId/platform-check', ({ params }) => {
    const check = db.platformChecks.get(String(params.scanId))
    return check ? HttpResponse.json(check) : detail(404, 'Scan was not started by a Git platform')
  }),

  http.get('*/api/v1/scans/:scanId', ({ params }) => {
    const scan = db.scans.find((s) => s.scan_id === params.scanId)
    return scan ? HttpResponse.json(advanceScan(scan)) : detail(404, 'Scan not found')
  }),

  http.post('*/api/v1/scans/:scanId/cancel', ({ params }) => {
    const scan = db.scans.find((s) => s.scan_id === params.scanId)
    if (!scan) return detail(404, 'Scan not found')
    if (scan.status !== 'pending' && scan.status !== 'running') {
      return detail(409, `Scan cannot be cancelled: scan is already ${scan.status}`)
    }
    Object.assign(scan, { status: 'cancelled', cancelled_at: new Date().toISOString() })
    return HttpResponse.json(scan)
  }),
]
