import type { ExposureLevel, ScanExecutionStatus } from '../api/types.ts'

export const SCAN_STATUS_LABELS: Record<ScanExecutionStatus, string> = {
  pending: 'Pending',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
  cancelled: 'Cancelled',
}

export const SCAN_STATUS_BADGE_CLASSES: Record<ScanExecutionStatus, string> = {
  pending: 'bg-surface-muted text-muted ring-control/50',
  running: 'bg-accent text-accent-fg ring-accent',
  completed: 'text-fg ring-control',
  failed: 'bg-danger-soft text-danger ring-danger/50',
  cancelled: 'bg-surface-muted text-muted ring-control/50',
}

/** Scanners the backend registers (backend/app/scans/configuration.py). */
export const SCANNERS = [{ id: 'git', label: 'Git secrets (Gitleaks)' }] as const

export const EXPOSURE_OPTIONS: { value: ExposureLevel; label: string; hint: string }[] = [
  { value: 'local', label: 'Local', hint: 'Only on developer machines' },
  { value: 'internal', label: 'Internal', hint: 'Visible inside the organization' },
  { value: 'public', label: 'Public', hint: 'Publicly accessible repository' },
]

export const EXPOSURE_SOURCE_LABELS: Record<string, string> = {
  requested: 'set when the scan was started',
  detected: 'detected',
  default: 'assumed',
}

/** Milliseconds from start to end, or 0 when either is unknown. */
export function millisecondsBetween(start: string | null, end: string | null): number {
  if (start === null || end === null) return 0
  return Math.max(Date.parse(end) - Date.parse(start), 0)
}

/** Human-readable duration between two ISO timestamps, e.g. "2m 05s"; null if unknown. */
export function formatDuration(start: string | null, end: string | null): string | null {
  if (start === null || end === null) return null
  const ms = Date.parse(end) - Date.parse(start)
  if (!Number.isFinite(ms) || ms < 0) return null
  const seconds = Math.round(ms / 1000)
  if (seconds < 60) return `${String(seconds)}s`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${String(minutes)}m ${String(seconds % 60).padStart(2, '0')}s`
  return `${String(Math.floor(minutes / 60))}h ${String(minutes % 60).padStart(2, '0')}m`
}

/** When the scan ended: completed, failed or cancelled. */
export function scanEndedAt(scan: {
  completed_at: string | null
  failed_at: string | null
  cancelled_at?: string | null
}) {
  return scan.completed_at ?? scan.failed_at ?? scan.cancelled_at ?? null
}

/** Pending and running scans can still be cancelled. */
export function isScanCancellable(scan: { status: ScanExecutionStatus }): boolean {
  return scan.status === 'pending' || scan.status === 'running'
}
