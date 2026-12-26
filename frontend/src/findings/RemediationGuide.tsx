import { useFindingRemediation } from '../api/queries.ts'
import { PageSection } from '../components/PageSection.tsx'

/** "How to fix" for a finding: ordered steps from the backend (#129). */
export function RemediationGuide({ findingId }: { findingId: string }) {
  const remediation = useFindingRemediation(findingId)

  return (
    <PageSection title="How to fix">
      {remediation.isPending ? (
        <p className="text-sm text-muted">Loading guidance…</p>
      ) : remediation.isError ? (
        <p className="text-sm text-muted">Guidance is unavailable right now.</p>
      ) : (
        <>
          <p className="font-medium">{remediation.data.title}</p>
          <p className="mt-1 max-w-prose text-muted">{remediation.data.summary}</p>
          <ol className="fix-steps">
            {remediation.data.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </>
      )}
    </PageSection>
  )
}
