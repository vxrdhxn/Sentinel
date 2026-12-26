import type { PolicyReport } from '../api/types.ts'
import { formatDateTime } from '../findings/events.ts'

interface GovernanceSummaryProps {
  /** In the order of the list below. */
  reports: PolicyReport[]
  metCount: number
  checkedAt: string
}

/** How many policies are met, with one mark for each in the order they are listed. */
export function GovernanceSummary({ reports, metCount, checkedAt }: GovernanceSummaryProps) {
  return (
    <div className="governance-summary">
      <p className="text-lg font-semibold tracking-tight">
        {/* Keyed by its value, so a new number is read in by the lamp. */}
        <span key={metCount} className="governance-met">
          {metCount}
        </span>{' '}
        of {reports.length} {reports.length === 1 ? 'policy' : 'policies'} met
      </p>
      <div aria-hidden="true" className="governance-marks">
        {reports.map((report) => (
          <span key={report.policy.id} data-met={report.compliant} />
        ))}
      </div>
      <p className="text-xs text-muted">
        Checked against the open findings on {formatDateTime(checkedAt)}
      </p>
    </div>
  )
}
