import { Link, useParams } from 'react-router'

import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function FindingDetailPage() {
  const { findingId = '' } = useParams()

  return (
    <>
      <nav aria-label="Breadcrumb" className="mb-4 text-sm">
        <Link to="/findings" className="text-accent hover:underline">
          ← Back to findings
        </Link>
      </nav>
      <PageHeader title="Finding details" description={`Finding ${findingId}`} />
      <EmptyState
        title="Details coming soon"
        description="Status, risk factors and history for this finding will appear here."
      />
    </>
  )
}
