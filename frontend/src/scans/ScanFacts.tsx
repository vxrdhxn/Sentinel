import type { ReactNode } from 'react'

import { isScanFinished } from '../api/queries.ts'
import type { ScanStatus } from '../api/types.ts'
import { ScanStatusBadge } from '../components/Badge.tsx'
import { formatDateTime } from '../findings/events.ts'
import { EXPOSURE_OPTIONS, EXPOSURE_SOURCE_LABELS, formatDuration, scanEndedAt } from './format.ts'

const SCAN_END_LABELS: Partial<Record<string, string>> = {
  failed: 'Failed',
  cancelled: 'Cancelled',
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-sm [overflow-wrap:anywhere]">{children}</dd>
    </div>
  )
}

/** The exposure the findings were scored with, where it came from, and why. */
function Exposure({ scan }: { scan: ScanStatus }) {
  if (scan.exposure == null) return '—'
  const option = EXPOSURE_OPTIONS.find(({ value }) => value === scan.exposure)
  return (
    <>
      {option?.label ?? scan.exposure}
      {scan.exposure_source != null && (
        <span className="text-muted">
          {' '}
          ({EXPOSURE_SOURCE_LABELS[scan.exposure_source] ?? scan.exposure_source})
        </span>
      )}
      {scan.exposure_reason != null && (
        <span className="mt-1 block text-xs text-muted">{scan.exposure_reason}</span>
      )}
    </>
  )
}

export function ScanFacts({ scan }: { scan: ScanStatus }) {
  const endedAt = scanEndedAt(scan)
  return (
    <section aria-label="Scan details" className="mt-10 border-t border-fg pt-4">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 lg:grid-cols-4">
        <Fact label="Status">
          <ScanStatusBadge status={scan.status} />
        </Fact>
        <Fact label="Target">{scan.target_id}</Fact>
        <Fact label="Findings">{scan.status === 'completed' ? scan.finding_count : '—'}</Fact>
        <Fact label="Duration">{formatDuration(scan.started_at, endedAt) ?? '—'}</Fact>
        <Fact label="Created">{formatDateTime(scan.created_at)}</Fact>
        <Fact label="Started">
          {scan.started_at === null ? '—' : formatDateTime(scan.started_at)}
        </Fact>
        <Fact label={SCAN_END_LABELS[scan.status] ?? 'Completed'}>
          {isScanFinished(scan) ? formatDateTime(endedAt ?? scan.created_at) : '—'}
        </Fact>
        <Fact label="Exposure">
          <Exposure scan={scan} />
        </Fact>
      </dl>
    </section>
  )
}
