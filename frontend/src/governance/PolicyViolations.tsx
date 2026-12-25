import { useId, useState } from 'react'

import type { PolicyReport } from '../api/types.ts'
import { SeverityBadge } from '../components/Badge.tsx'
import { formatLocation } from '../findings/format.ts'
import { Link } from '../navigation/links.tsx'
import { openFor, sourceLabel } from './format.ts'

/** Shown before the rest is asked for, so one badly broken policy does not bury the others. */
const FIRST_SHOWN = 5

interface PolicyViolationsProps {
  report: PolicyReport
  checkedAt: string
}

/** The findings that break a policy. The report holds a sample of them, not always all. */
export function PolicyViolations({ report, checkedAt }: PolicyViolationsProps) {
  const [expanded, setExpanded] = useState(false)
  const listId = useId()
  const { policy, sample, violations } = report
  const shown = expanded ? sample : sample.slice(0, FIRST_SHOWN)
  const notInReport = violations - sample.length

  return (
    <div>
      <ul id={listId} aria-label={`${policy.name} violations`} className="policy-violations">
        {shown.map((finding) => (
          <li key={finding.id}>
            <SeverityBadge severity={finding.severity} />
            <div className="min-w-0">
              <Link to={`/findings/${finding.id}`} className="ruled-link font-mono">
                {finding.repository}: {formatLocation(finding)}
              </Link>
              <p className="text-xs text-muted">
                {sourceLabel(finding.source)}, {finding.owner ?? 'unowned'},{' '}
                {openFor(finding.created_at, checkedAt)}
              </p>
            </div>
          </li>
        ))}
      </ul>
      {sample.length > FIRST_SHOWN && (
        <button
          type="button"
          className="row-action"
          aria-expanded={expanded}
          aria-controls={listId}
          onClick={() => {
            setExpanded(!expanded)
          }}
        >
          {expanded ? 'Show fewer' : `Show ${String(sample.length - FIRST_SHOWN)} more`}
        </button>
      )}
      {notInReport > 0 && (expanded || sample.length <= FIRST_SHOWN) && (
        <p className="mt-2 text-xs text-muted">and {notInReport} more</p>
      )}
    </div>
  )
}
