import type { Finding } from '../api/types.ts'
import { PageSection } from '../components/PageSection.tsx'
import { FindingsTable } from '../findings/FindingsTable.tsx'
import { Link } from '../navigation/links.tsx'
import { mostUrgent } from './summary.ts'

interface UrgentFindingsProps {
  findings: Finding[]
  /** How many there are in all; `findings` may hold only some of them. */
  total: number
}

/** The findings behind the leading figure, so the next step is one click away. */
export function UrgentFindings({ findings, total }: UrgentFindingsProps) {
  const shown = mostUrgent(findings)
  return (
    <PageSection
      title="Needs attention"
      action={
        <Link to="/findings" className="text-accent-ink">
          View all findings
        </Link>
      }
    >
      {shown.length === 0 ? (
        <p className="text-muted">No critical or high finding is open.</p>
      ) : (
        <>
          <FindingsTable findings={shown} updating={false} />
          {total > shown.length && (
            <p className="mt-3 text-xs text-muted">
              Showing {shown.length} of {total}, critical first.
            </p>
          )}
        </>
      )}
    </PageSection>
  )
}
