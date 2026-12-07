import { useId } from 'react'

import { useFindingRemediation } from '../api/queries.ts'

/** "How to fix" for a finding: ordered steps from the backend (#129). */
export function RemediationGuide({ findingId }: { findingId: string }) {
  const headingId = useId()
  const remediation = useFindingRemediation(findingId)

  return (
    <section aria-labelledby={headingId} className="rounded-lg border border-border bg-surface p-4">
      <h2 id={headingId} className="mb-3 text-sm font-semibold">
        How to fix
      </h2>
      {remediation.isPending ? (
        <p className="text-sm text-muted">Loading guidance…</p>
      ) : remediation.isError ? (
        <p className="text-sm text-muted">Guidance is unavailable right now.</p>
      ) : (
        <>
          <p className="text-sm font-medium">{remediation.data.title}</p>
          <p className="mt-1 text-sm text-muted">{remediation.data.summary}</p>
          <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm">
            {remediation.data.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </>
      )}
    </section>
  )
}
