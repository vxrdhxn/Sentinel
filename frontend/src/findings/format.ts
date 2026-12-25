import type {
  FileContext,
  Finding,
  FindingStatus,
  Liveness,
  SecretType,
  Severity,
} from '../api/types.ts'

export const SEVERITY_LABELS: Record<Severity, string> = {
  critical: 'Critical',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

/** Severity colors used everywhere a severity is shown (badges, charts, filters). */
export const SEVERITY_BADGE_CLASSES: Record<Severity, string> = {
  critical: 'bg-glow text-glow-fg ring-glow',
  high: 'bg-glow-soft text-glow-ink ring-glow-ink',
  medium: 'text-glow-ink ring-glow-ink/50',
  low: 'bg-surface-muted text-muted ring-control/50',
}

export const STATUS_LABELS: Record<FindingStatus, string> = {
  discovered: 'Discovered',
  confirmed: 'Confirmed',
  false_positive: 'False positive',
  remediated: 'Remediated',
}

export const STATUS_BADGE_CLASSES: Record<FindingStatus, string> = {
  discovered: 'text-fg ring-control',
  confirmed: 'bg-accent text-accent-fg ring-accent',
  false_positive: 'bg-surface-muted text-muted ring-control/50',
  remediated: 'text-fg ring-control',
}

/** Remediated, and a rescan found it gone. */
export const PROVEN_BADGE_CLASSES = 'bg-verified-soft text-verified-ink ring-verified/50'

export const FILE_CONTEXT_LABELS: Record<FileContext, string> = {
  test: 'Test',
  example: 'Example or template',
  documentation: 'Documentation',
  ci: 'CI/CD pipeline',
  infrastructure: 'Infrastructure as code',
  deployment: 'Deployment',
  configuration: 'Configuration',
  source: 'Source code',
  unknown: 'Other file',
}

/** `path:line`, `path`, or an em dash when the finding has no file location. */
export function formatLocation(finding: Pick<Finding, 'file_path' | 'line_number'>): string {
  if (finding.file_path === null || finding.file_path === '') return '—'
  return finding.line_number === null
    ? finding.file_path
    : `${finding.file_path}:${String(finding.line_number)}`
}

export function formatRiskScore(score: number | null): string {
  return score === null ? '—' : score.toFixed(1)
}

const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

export function formatDate(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '—' : dateFormatter.format(date)
}

/** Solid fills for chart bars, matching the badge colors in both themes. */
export const SEVERITY_BAR_CLASSES: Record<Severity, string> = {
  critical: 'bg-glow',
  high: 'bg-glow/75',
  medium: 'bg-glow/45',
  low: 'bg-control',
}

export const STATUS_BAR_CLASSES: Record<FindingStatus, string> = {
  discovered: 'bg-fg/70',
  confirmed: 'bg-fg',
  false_positive: 'bg-control',
  remediated: 'bg-verified',
}

export const SECRET_TYPE_LABELS: Record<SecretType, string> = {
  api_key: 'API key',
  access_token: 'Access token',
  cloud_credential: 'Cloud credential',
  private_key: 'Private key',
  database_credential: 'Database credential',
  auth_token: 'Authentication token',
  generic_credential: 'Credential',
  unknown: 'Unknown',
}

/** Whether the credential's provider accepted it at the last check (#156). */
export const LIVENESS_LABELS: Record<Liveness, string> = {
  active: 'Active',
  inactive: 'Inactive',
  unknown: 'Unknown',
}

export const LIVENESS_DESCRIPTIONS: Record<Liveness, string> = {
  active: 'The provider accepted this credential. Revoke it first.',
  inactive: 'The provider rejected this credential: it is revoked or expired.',
  unknown: 'The provider could not be asked or gave an unexpected answer.',
}

export const LIVENESS_BADGE_CLASSES: Record<Liveness, string> = {
  active: 'bg-glow text-glow-fg ring-glow',
  inactive: 'bg-surface-muted text-muted ring-control/50',
  unknown: 'text-fg ring-control',
}
