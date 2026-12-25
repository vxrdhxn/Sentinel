import { useRef } from 'react'
import { useParams } from 'react-router'

import { useFinding } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ActivityTimeline } from '../findings/ActivityTimeline.tsx'
import { NoteForm, OwnerForm, StatusForm } from '../findings/FindingActions.tsx'
import { AIAnalysisPanel } from '../findings/AIAnalysisPanel.tsx'
import { FindingContext } from '../findings/FindingContext.tsx'
import { FindingProgress } from '../findings/FindingProgress.tsx'
import { FindingSummary } from '../findings/FindingSummary.tsx'
import { formatLocation } from '../findings/format.ts'
import { RemediationGuide } from '../findings/RemediationGuide.tsx'
import { Link } from '../navigation/links.tsx'

const backLink = (
  <nav aria-label="Breadcrumb" className="mb-4 text-sm">
    <Link to="/findings" className="text-accent hover:underline">
      ← Back to findings
    </Link>
  </nav>
)

export function FindingDetailPage() {
  const { findingId = '' } = useParams()
  const finding = useFinding(findingId)
  const { user } = useSession()
  const actionsRef = useRef<HTMLDivElement>(null)

  if (finding.isPending) {
    return (
      <>
        {backLink}
        <SheetLoading label="Loading finding…" />
      </>
    )
  }

  if (finding.isError) {
    return (
      <>
        {backLink}
        {finding.error.kind === 'not_found' ? (
          <EmptyState
            title="Finding not found"
            description="It may have been removed, or the link is incorrect."
          />
        ) : (
          <ErrorState
            title="Could not load this finding"
            message={finding.error.message}
            onRetry={() => {
              void finding.refetch()
            }}
          />
        )}
      </>
    )
  }

  const data = finding.data
  return (
    <>
      {backLink}
      <PageHeader
        title={formatLocation(data)}
        titleTransition="finding-title"
        description={`Finding in ${data.repository}`}
      />
      <FindingProgress
        finding={data}
        onChangeStatus={() => {
          // Focusing the field also scrolls to it.
          actionsRef.current?.querySelector('select')?.focus()
        }}
      />
      <FindingSummary finding={data} />
      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-10">
          <RemediationGuide findingId={data.id} />
          <FindingContext finding={data} />
          <AIAnalysisPanel findingId={data.id} />
          <ActivityTimeline findingId={data.id} />
        </div>
        {/* Keyed, so a half-written note never moves to another finding. */}
        <div key={data.id} ref={actionsRef} className="space-y-8">
          {user?.role === 'viewer' ? (
            <p className="border-t border-fg pt-3 text-sm text-muted">
              Viewers can read findings. An analyst or administrator can change this one.
            </p>
          ) : (
            <>
              <StatusForm finding={data} />
              <OwnerForm finding={data} />
              <NoteForm finding={data} />
            </>
          )}
        </div>
      </div>
    </>
  )
}
