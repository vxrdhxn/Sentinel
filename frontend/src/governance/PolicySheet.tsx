import type { CSSProperties } from 'react'

import type { PolicyReport } from '../api/types.ts'
import { sourceLabel } from './format.ts'
import { PolicyActions } from './PolicyActions.tsx'
import { PolicyViolations } from './PolicyViolations.tsx'

/** For each source, the part of its open findings that breaks the policy. */
function SourceShares({ report }: { report: PolicyReport }) {
  return (
    <ul aria-label={`${report.policy.name} by source`} className="policy-sources">
      {report.by_source.map((item) => (
        <li key={item.source}>
          {sourceLabel(item.source)}: {item.violations} of {item.in_scope} open{' '}
          {item.in_scope === 1 ? 'finding' : 'findings'}{' '}
          {item.violations === 1 ? 'breaks' : 'break'} it
          <span
            aria-hidden="true"
            className="policy-share"
            style={
              {
                '--share': item.in_scope === 0 ? 0 : item.violations / item.in_scope,
              } as CSSProperties
            }
          />
        </li>
      ))}
      {report.by_source.length === 0 && <li>No open findings in scope.</li>}
    </ul>
  )
}

function Verdict({ report }: { report: PolicyReport }) {
  if (report.compliant) return <p className="policy-verdict">Met</p>
  return (
    <p className="policy-verdict">
      <span className="policy-count">{report.violations}</span>{' '}
      {report.violations === 1 ? 'violation' : 'violations'}
    </p>
  )
}

interface PolicySheetProps {
  report: PolicyReport
  checkedAt: string
  canManage: boolean
  onChanged: (message: string) => void
}

/** One policy: what it asks for on the left, how the findings measure up on the right. */
export function PolicySheet({ report, checkedAt, canManage, onChanged }: PolicySheetProps) {
  const { policy } = report
  return (
    <section aria-label={policy.name} className="policy" data-met={report.compliant}>
      <div className="policy-terms">
        <h2 className="text-lg font-semibold tracking-tight">{policy.name}</h2>
        <p>{policy.description}</p>
        <p className="mt-1 mb-2 text-xs text-muted">
          {policy.sources.length === 0
            ? 'All sources'
            : policy.sources.map((source) => sourceLabel(source)).join(', ')}
        </p>
        {canManage && <PolicyActions policy={policy} onChanged={onChanged} />}
      </div>
      <div className="policy-result">
        <Verdict report={report} />
        <SourceShares report={report} />
        {report.sample.length > 0 && <PolicyViolations report={report} checkedAt={checkedAt} />}
      </div>
    </section>
  )
}
