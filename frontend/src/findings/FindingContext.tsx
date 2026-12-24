import { useId, type ReactNode } from 'react'

import { useRelatedFindings } from '../api/queries.ts'
import type { Finding } from '../api/types.ts'
import { Link } from '../navigation/links.tsx'
import { formatDateTime } from './events.ts'
import { FILE_CONTEXT_LABELS, formatLocation } from './format.ts'

const HIGH_IMPACT = new Set(['ci', 'infrastructure', 'deployment'])

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="sm:flex sm:gap-4">
      <dt className="text-muted sm:w-40 sm:shrink-0">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  )
}

function presence(finding: Finding): ReactNode {
  if (finding.in_current_tree === true) return 'Yes, in the current code'
  if (finding.in_current_tree === false) {
    return (
      <>
        Only in Git history.{' '}
        <span className="text-muted">
          Deleting the file does not remove it; rotate the credential.
        </span>
      </>
    )
  }
  return <span className="text-muted">Unknown</span>
}

function RelatedList({ findingId }: { findingId: string }) {
  const related = useRelatedFindings(findingId)
  if (related.isPending) return <p className="text-muted">Looking for other occurrences…</p>
  if (related.isError) return <p className="text-muted">Other occurrences are unavailable.</p>
  const { items, total } = related.data
  if (total === 0) return <p className="text-muted">Not found anywhere else.</p>
  return (
    <>
      <p>
        The same value was found in {total} other place{total === 1 ? '' : 's'}. Rotating it fixes
        all of them.
      </p>
      <ul className="mt-2 space-y-1">
        {items.map((item) => (
          <li key={item.id}>
            <Link
              to={`/findings/${item.id}`}
              className="font-mono break-all text-accent hover:underline"
            >
              {item.repository}: {formatLocation(item)}
            </Link>
          </li>
        ))}
      </ul>
      {total > items.length && (
        <p className="mt-1 text-xs text-muted">and {total - items.length} more</p>
      )}
    </>
  )
}

/** Where the finding lives and how it got there: context analysis. */
export function FindingContext({ finding }: { finding: Finding }) {
  const headingId = useId()
  const context = finding.file_context ?? null

  return (
    <section aria-labelledby={headingId} className="rounded-lg border border-border bg-surface p-4">
      <h2 id={headingId} className="mb-3 text-sm font-semibold">
        Context
      </h2>
      {context === null && finding.commit_sha == null ? (
        <p className="text-sm text-muted">
          No context yet. Rescan the target to analyse where this secret lives.
        </p>
      ) : (
        <dl className="space-y-2 text-sm">
          <Row label="File type">
            {context === null ? '—' : FILE_CONTEXT_LABELS[context]}
            {context !== null && HIGH_IMPACT.has(context) && (
              <span className="ml-2 text-xs text-muted">
                can reach pipelines or infrastructure, so it is scored as high impact
              </span>
            )}
          </Row>
          <Row label="In current code">{presence(finding)}</Row>
          <Row label="Introduced">
            {finding.commit_sha == null ? (
              <span className="text-muted">Unknown</span>
            ) : (
              <>
                in commit <code className="font-mono">{finding.commit_sha.slice(0, 12)}</code>
                {finding.commit_author != null && <> by {finding.commit_author}</>}
                {finding.committed_at != null && <> on {formatDateTime(finding.committed_at)}</>}
              </>
            )}
          </Row>
        </dl>
      )}
      <div className="mt-4 border-t border-border pt-3 text-sm">
        <h3 className="mb-1 font-medium">Same secret elsewhere</h3>
        <RelatedList findingId={finding.id} />
      </div>
    </section>
  )
}
