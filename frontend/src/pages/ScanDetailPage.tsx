import type { ReactNode } from 'react'
import { useParams } from 'react-router'

import { isScanFinished, useCancelScan, useScan } from '../api/queries.ts'
import { ScanStatusBadge } from '../components/Badge.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass } from '../components/styles.ts'
import { formatDateTime } from '../findings/events.ts'
import { Link } from '../navigation/links.tsx'
import {
  EXPOSURE_OPTIONS,
  EXPOSURE_SOURCE_LABELS,
  formatDuration,
  isScanCancellable,
  scanEndedAt,
} from '../scans/format.ts'
import { PlatformCheckPanel } from '../scans/PlatformCheckPanel.tsx'

const SCAN_END_LABELS: Partial<Record<string, string>> = {
  failed: 'Failed',
  cancelled: 'Cancelled',
}

/** Poll interval while the scan is pending or running. */
export const SCAN_POLL_MS = 2000

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium tracking-wide text-muted uppercase">{label}</dt>
      <dd className="mt-1 text-sm">{children}</dd>
    </div>
  )
}

function CancelScanButton({ scanId }: { scanId: string }) {
  const mutation = useCancelScan(scanId)
  return (
    <div className="mb-4">
      <button
        type="button"
        className={buttonClass}
        disabled={mutation.isPending}
        onClick={() => {
          mutation.mutate()
        }}
      >
        {mutation.isPending ? 'Cancelling…' : 'Cancel scan'}
      </button>
      {mutation.error !== null && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {mutation.error.message}
        </p>
      )}
    </div>
  )
}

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

  if (scan.isPending) {
    return (
      <>
        {backLink}
        <LoadingState label="Loading scan…" />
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
  const finished = isScanFinished(data)
  const targetFindings = `/findings?target=${encodeURIComponent(data.target_id)}`
  const duration = formatDuration(data.started_at, scanEndedAt(data))

  return (
    <>
      {backLink}
      <PageHeader
        title={`Scan of ${data.target_id}`}
        titleTransition="opened-title"
        description={`Scan ${data.scan_id}`}
      />

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted">
        {data.status === 'pending' && 'Waiting to start… this page updates automatically.'}
        {data.status === 'running' && 'Scanning… this page updates automatically.'}
        {data.status === 'completed' &&
          `Scan completed with ${String(data.finding_count)} finding${data.finding_count === 1 ? '' : 's'}.`}
        {data.status === 'failed' && 'Scan failed.'}
        {data.status === 'cancelled' && 'Scan cancelled. Its findings were not recorded.'}
      </p>

      {isScanCancellable(data) && <CancelScanButton scanId={data.scan_id} />}

      {data.status === 'failed' && data.error !== null && (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-danger/30 bg-danger-soft px-4 py-3 text-sm"
        >
          <p className="font-medium text-danger">Error</p>
          <p className="mt-1">{data.error}</p>
        </div>
      )}

      <section aria-label="Scan details" className="rounded-lg border border-border bg-surface p-4">
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status">
            <ScanStatusBadge status={data.status} />
          </Field>
          <Field label="Target">{data.target_id}</Field>
          <Field label="Findings">{data.status === 'completed' ? data.finding_count : '—'}</Field>
          <Field label="Created">{formatDateTime(data.created_at)}</Field>
          <Field label="Started">
            {data.started_at === null ? '—' : formatDateTime(data.started_at)}
          </Field>
          <Field label={SCAN_END_LABELS[data.status] ?? 'Completed'}>
            {finished ? formatDateTime(scanEndedAt(data) ?? data.created_at) : '—'}
          </Field>
          <Field label="Duration">{duration ?? '—'}</Field>
          <Field label="Exposure">
            {data.exposure == null ? (
              '—'
            ) : (
              <>
                {EXPOSURE_OPTIONS.find((option) => option.value === data.exposure)?.label ??
                  data.exposure}
                {data.exposure_source != null && (
                  <span className="text-muted">
                    {' '}
                    ({EXPOSURE_SOURCE_LABELS[data.exposure_source] ?? data.exposure_source})
                  </span>
                )}
                {data.exposure_reason != null && (
                  <span className="mt-1 block text-xs text-muted">{data.exposure_reason}</span>
                )}
              </>
            )}
          </Field>
        </dl>
      </section>

      <PlatformCheckPanel scanId={data.scan_id} finished={finished} />

      {data.status === 'completed' && (
        <p className="mt-4 text-sm">
          <Link to={targetFindings} className="text-accent hover:underline">
            View findings for {data.target_id}
          </Link>
        </p>
      )}
    </>
  )
}
