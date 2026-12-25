import { useParams } from 'react-router'

import { isScanFinished, useRefreshAfterScan, useScan } from '../api/queries.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { Link } from '../navigation/links.tsx'
import { PlatformCheckPanel } from '../scans/PlatformCheckPanel.tsx'
import { ScanFacts } from '../scans/ScanFacts.tsx'
import { ScanOutcomePanel } from '../scans/ScanOutcomePanel.tsx'

/** Poll interval while the scan is pending or running. */
export const SCAN_POLL_MS = 2000

const backLink = (
  <nav aria-label="Breadcrumb" className="mb-4 text-sm">
    <Link to="/scans" className="text-accent hover:underline">
      ← Back to scans
    </Link>
  </nav>
)

export function ScanDetailPage() {
  const { scanId = '' } = useParams()
  const scan = useScan(scanId, {
    // Keep polling until the scan reaches a final state.
    refetchInterval: (query) => (isScanFinished(query.state.data) ? false : SCAN_POLL_MS),
  })

  useRefreshAfterScan(scan.data)

  if (scan.isPending) {
    return (
      <>
        {backLink}
        <SheetLoading label="Loading scan…" />
      </>
    )
  }

  if (scan.isError) {
    return (
      <>
        {backLink}
        {scan.error.kind === 'not_found' ? (
          <EmptyState title="Scan not found" description="The link may be incorrect." />
        ) : (
          <ErrorState
            title="Could not load this scan"
            message={scan.error.message}
            onRetry={() => {
              void scan.refetch()
            }}
          />
        )}
      </>
    )
  }

  const data = scan.data
  return (
    <>
      {backLink}
      <PageHeader
        title={`Scan of ${data.target_id}`}
        titleTransition="opened-title"
        description={`Scan ${data.scan_id}`}
      />
      <ScanOutcomePanel scan={data} />
      <ScanFacts scan={data} />
      <PlatformCheckPanel scanId={data.scan_id} finished={isScanFinished(data)} />
    </>
  )
}
