import type { FindingSourceName, PolicyKind, PolicyReport } from '../api/types.ts'

export const SOURCES: { value: FindingSourceName; label: string }[] = [
  { value: 'git', label: 'Git' },
  { value: 'kubernetes', label: 'Kubernetes' },
  { value: 'cloud', label: 'Cloud' },
  { value: 'cicd', label: 'CI/CD' },
]

export const POLICY_KINDS: { value: PolicyKind; label: string }[] = [
  { value: 'remediation_sla', label: 'Remediation deadline' },
  { value: 'ownership_required', label: 'Ownership required' },
  { value: 'no_active_credentials', label: 'No live credentials' },
  { value: 'no_reused_credentials', label: 'No reused secrets' },
]

export function sourceLabel(source: FindingSourceName): string {
  return SOURCES.find((item) => item.value === source)?.label ?? source
}

/** Broken policies first, the most violations leading; the rest by name. */
export function byUrgency(reports: PolicyReport[]): PolicyReport[] {
  return [...reports].sort(
    (a, b) => b.violations - a.violations || a.policy.name.localeCompare(b.policy.name),
  )
}

const DAY_MS = 86_400_000

/** How long a finding has been open, in whole days. */
export function openFor(createdAt: string, now: string): string {
  const days = Math.max(Math.floor((Date.parse(now) - Date.parse(createdAt)) / DAY_MS), 0)
  if (days === 0) return 'open since today'
  return `open ${String(days)} day${days === 1 ? '' : 's'}`
}
