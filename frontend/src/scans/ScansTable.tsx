import { useRef, type CSSProperties } from 'react'
import { useViewTransitionState } from 'react-router'

import type { ScanStatus } from '../api/types.ts'
import { ScanStatusBadge } from '../components/Badge.tsx'
import { formatDateTime } from '../findings/events.ts'
import { useNow } from '../motion/useNow.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { Link } from '../navigation/links.tsx'
import { usePageNavigate } from '../navigation/transitions.ts'
import { formatDuration, SCAN_STATUS_LABELS, scanEndedAt } from './format.ts'

const COLUMNS = ['Status', 'Target', 'Started', 'Duration', 'Findings']

/** Milliseconds from start to end, or 0 when either is unknown. */
function scanLength(scan: ScanStatus): number {
  const endedAt = scanEndedAt(scan)
  if (scan.started_at === null || endedAt === null) return 0
  return Math.max(Date.parse(endedAt) - Date.parse(scan.started_at), 0)
}

/** How long a running scan has been going. The API reports no percentage, so none is shown. */
function ElapsedTime({ startedAt }: { startedAt: string }) {
  const now = useNow(true)
  const elapsed = formatDuration(startedAt, new Date(now).toISOString()) ?? '0s'
  return (
    <>
      {elapsed} so far
      <span aria-hidden="true" className="scan-pass-active lamp-track mt-1.5 block h-[0.1875rem]" />
    </>
  )
}

function ScanTime({ scan, longest }: { scan: ScanStatus; longest: number }) {
  if (scan.status === 'pending') return 'Waiting to start'
  if (scan.status === 'running' && scan.started_at !== null) {
    return <ElapsedTime startedAt={scan.started_at} />
  }
  const length = scanLength(scan)
  return (
    <>
      {formatDuration(scan.started_at, scanEndedAt(scan)) ?? '—'}
      {length > 0 && (
        <span
          aria-hidden="true"
          className="scan-pass"
          style={{ '--share': length / longest } as CSSProperties}
        />
      )}
    </>
  )
}

function ScanRow({ scan, longest }: { scan: ScanStatus; longest: number }) {
  const navigate = usePageNavigate()
  const path = `/scans/${scan.scan_id}`
  const carried = useViewTransitionState(path)
  const completed = scan.status === 'completed'

  return (
    <tr
      role="row"
      data-row={scan.scan_id}
      data-status={scan.status}
      onClick={(event) => {
        // The link in the row has already handled its own click.
        if (event.defaultPrevented) return
        navigate(path)
      }}
      className="ruled-row scan-row"
    >
      <td role="cell" className="scan-status">
        <ScanStatusBadge status={scan.status} />
      </td>
      <td role="cell" className="scan-target">
        {/* The link keeps rows reachable by keyboard and screen readers. */}
        <Link
          to={path}
          aria-label={`Scan of ${scan.target_id} (${SCAN_STATUS_LABELS[scan.status]})`}
          className="ruled-link"
          style={carried ? { viewTransitionName: 'opened-title' } : undefined}
        >
          {scan.target_id}
        </Link>
      </td>
      <td role="cell" className="scan-started text-muted">
        {formatDateTime(scan.started_at ?? scan.created_at)}
      </td>
      <td role="cell" className="scan-time text-muted">
        <ScanTime scan={scan} longest={longest} />
      </td>
      <td
        role="cell"
        className="ruled-figure scan-count"
        data-quiet={!completed || scan.finding_count === 0}
      >
        {completed ? scan.finding_count : '—'}
      </td>
    </tr>
  )
}

interface ScansTableProps {
  scans: ScanStatus[]
  /** Newer results are on the way; these stay readable meanwhile. */
  updating: boolean
}

/** The scan history, newest first. A mark in the margin means running, or failed. */
export function ScansTable({ scans, updating }: ScansTableProps) {
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  useRowMotion(bodyRef, scans)
  const longest = Math.max(...scans.map(scanLength), 1)

  return (
    <div className="ruled-frame">
      <div aria-hidden="true" className={`h-0.5 text-fg ${updating ? 'lamp-track' : ''}`} />
      <table role="table" className="ruled-table">
        <caption className="sr-only">Scan history</caption>
        <thead role="rowgroup">
          <tr role="row">
            {COLUMNS.map((column) => (
              <th key={column} role="columnheader" scope="col" data-numeric={column === 'Findings'}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody ref={bodyRef} role="rowgroup">
          {scans.map((scan) => (
            <ScanRow key={scan.scan_id} scan={scan} longest={longest} />
          ))}
        </tbody>
      </table>
    </div>
  )
}
