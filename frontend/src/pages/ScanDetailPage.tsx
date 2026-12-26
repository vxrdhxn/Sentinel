import { useParams } from 'react-router'

import { isScanFinished, useRefreshAfterScan, useScan } from '../api/queries.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageBanner } from '../components/PageBanner.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { PlatformCheckPanel } from '../scans/PlatformCheckPanel.tsx'
import { ScanFacts } from '../scans/ScanFacts.tsx'
import { ScanOutcomePanel } from '../scans/ScanOutcomePanel.tsx'

/** Poll interval while the scan is pending or running. */
export const SCAN_POLL_MS = 2000

const BACK = { to: '/scans', label: 'Back to scans' }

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
        <PageBanner back={BACK} />
        <SheetLoading label="Loading scan…" />
      </>
    )
  }

  if (scan.isError) {
    return (
      <>
        <PageBanner back={BACK} />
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
      <PageHeader
        back={BACK}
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
