import type { ReactNode } from 'react'

import type { Finding } from '../api/types.ts'
import { LivenessBadge, SeverityBadge, StatusBadge } from '../components/Badge.tsx'
import { Link } from '../navigation/links.tsx'
import { riskWidth } from '../story/riskWidth.ts'
import { formatDateTime } from './events.ts'
import { formatRiskScore, SECRET_TYPE_LABELS } from './format.ts'
import { standingOf, verificationNote } from './verification.ts'

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="fact">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-sm">{children}</dd>
    </div>
  )
}

/** The finding's facts, led by its risk score: the wider the number, the higher the risk. */
export function FindingSummary({ finding }: { finding: Finding }) {
  const standing = standingOf(finding)
  const note = verificationNote(finding)

  return (
    <section aria-label="Summary">
      <dl className="facts">
        <div className="fact fact-risk">
          <dt className="text-xs text-muted">Risk score</dt>
          <dd
            className="risk-figure"
            data-standing={standing}
            style={{ fontVariationSettings: riskWidth(finding.risk_score ?? 0) }}
          >
            {formatRiskScore(finding.risk_score)}
          </dd>
        </div>
        <Fact label="Severity">
          <SeverityBadge severity={finding.severity} quiet={standing !== 'exposed'} />
        </Fact>
        <Fact label="Status">
          <StatusBadge status={finding.status} proven={standing === 'proven'} />
          {note !== null && <span className="ml-2 text-xs text-muted">{note}</span>}
        </Fact>
        <Fact label="Owner">{finding.owner ?? <span className="text-muted">Unassigned</span>}</Fact>
        <Fact label="Target">
          <Link
            to={`/findings?target=${encodeURIComponent(finding.repository)}`}
            className="text-accent-ink"
          >
            {finding.repository}
          </Link>
        </Fact>
        <Fact label="Secret type">
          {finding.secret_type ? SECRET_TYPE_LABELS[finding.secret_type] : '—'}
        </Fact>
        <Fact label="Credential">
          {finding.liveness ? (
            <>
              <LivenessBadge liveness={finding.liveness} />
              {finding.liveness_checked_at && (
                <span className="ml-2 text-xs text-muted">
                  checked {formatDateTime(finding.liveness_checked_at)}
                </span>
              )}
            </>
          ) : (
            <span className="text-muted">Not checked</span>
          )}
        </Fact>
        <Fact label="Detection confidence">{Math.round(finding.confidence * 100)}%</Fact>
        <Fact label="Source">{finding.source}</Fact>
        <Fact label="Discovered">{formatDateTime(finding.created_at)}</Fact>
      </dl>
    </section>
  )
}
