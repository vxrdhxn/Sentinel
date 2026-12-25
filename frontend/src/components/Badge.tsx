import type { FindingStatus, Liveness, ScanExecutionStatus, Severity } from '../api/types.ts'
import {
  LIVENESS_BADGE_CLASSES,
  LIVENESS_DESCRIPTIONS,
  LIVENESS_LABELS,
  PROVEN_BADGE_CLASSES,
  SEVERITY_BADGE_CLASSES,
  SEVERITY_LABELS,
  STATUS_BADGE_CLASSES,
  STATUS_LABELS,
} from '../findings/format.ts'
import { SCAN_STATUS_BADGE_CLASSES, SCAN_STATUS_LABELS } from '../scans/format.ts'

const BASE =
  'inline-flex items-center rounded-sm px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset'

interface SeverityBadgeProps {
  severity: Severity
  /** The credential is no longer exposed, so the severity must not glow. */
  quiet?: boolean
}

export function SeverityBadge({ severity, quiet = false }: SeverityBadgeProps) {
  return (
    <span
      className={`${BASE} ${quiet ? 'text-muted ring-control/50' : SEVERITY_BADGE_CLASSES[severity]}`}
    >
      {SEVERITY_LABELS[severity]}
    </span>
  )
}

interface StatusBadgeProps {
  status: FindingStatus
  /** A rescan proved the fix. Only then may the badge be green. */
  proven?: boolean
}

export function StatusBadge({ status, proven = false }: StatusBadgeProps) {
  return (
    <span className={`${BASE} ${proven ? PROVEN_BADGE_CLASSES : STATUS_BADGE_CLASSES[status]}`}>
      {STATUS_LABELS[status]}
    </span>
  )
}

export function LivenessBadge({ liveness }: { liveness: Liveness }) {
  return (
    <span
      className={`${BASE} ${LIVENESS_BADGE_CLASSES[liveness]}`}
      title={LIVENESS_DESCRIPTIONS[liveness]}
    >
      {LIVENESS_LABELS[liveness]}
    </span>
  )
}

export function ScanStatusBadge({ status }: { status: ScanExecutionStatus }) {
  return (
    <span className={`${BASE} ${SCAN_STATUS_BADGE_CLASSES[status]}`}>
      {status === 'running' && <span aria-hidden="true" className="lamp-track mr-1.5 h-0.5 w-3" />}
      {SCAN_STATUS_LABELS[status]}
    </span>
  )
}
