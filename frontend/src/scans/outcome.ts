import type { ScanStatus } from '../api/types.ts'
import { formatDuration, isScanCancellable, millisecondsBetween, scanEndedAt } from './format.ts'

/** The one thing to know about a scan right now. */
export interface ScanOutcome {
  headline: string
  note: string
}

export function outcomeOf(scan: ScanStatus): ScanOutcome {
  switch (scan.status) {
    case 'pending':
      return { headline: 'Waiting to start', note: 'This page updates automatically.' }
    case 'running':
      return { headline: 'Scanning…', note: 'This page updates automatically.' }
    case 'failed':
      return {
        headline: 'Scan failed',
        note: scan.error === null ? 'The server gave no reason.' : 'The server gave this reason:',
      }
    case 'cancelled':
      return { headline: 'Scan cancelled', note: 'Its findings were not recorded.' }
    case 'completed':
      return completedOutcome(scan)
  }
}

function completedOutcome(scan: ScanStatus): ScanOutcome {
  const duration = formatDuration(scan.started_at, scanEndedAt(scan))
  const note = duration === null ? 'Scan completed.' : `Scan completed in ${duration}.`
  if (scan.finding_count === 0) return { headline: 'No findings', note }
  const noun = scan.finding_count === 1 ? 'finding' : 'findings'
  return { headline: `${String(scan.finding_count)} ${noun}`, note }
}

export type StageState = 'ahead' | 'active' | 'done' | 'failed' | 'cancelled' | 'skipped'

/** A stretch of the scan's time: waiting in the queue, or scanning. */
export interface ScanStage {
  label: string
  state: StageState
  /** Readable length; null if it never began or is unknown. */
  duration: string | null
  /** Part of the whole time so far, from 0 to 1. */
  share: number
}

/** The scan's time from being requested to its end, or to `now` while it is in progress. */
export function stagesOf(scan: ScanStatus, now: number): [ScanStage, ScanStage] {
  const inProgress = isScanCancellable(scan)
  const end = inProgress ? new Date(now).toISOString() : scanEndedAt(scan)
  const waitEnd = scan.started_at ?? end
  const waited = millisecondsBetween(scan.created_at, waitEnd)
  const scanned = millisecondsBetween(scan.started_at, end)
  const total = waited + scanned
  const waitShare = total === 0 ? Number(scan.started_at === null) : waited / total

  return [
    {
      label: scan.status === 'pending' ? 'Waiting' : 'Waited',
      state: scan.status === 'pending' ? 'active' : 'done',
      duration: formatDuration(scan.created_at, waitEnd),
      share: waitShare,
    },
    {
      label: inProgress ? 'Scanning' : 'Scanned',
      state: scanningState(scan),
      duration: formatDuration(scan.started_at, end),
      share: 1 - waitShare,
    },
  ]
}

function scanningState(scan: ScanStatus): StageState {
  if (scan.status === 'pending') return 'ahead'
  if (scan.status === 'running') return 'active'
  if (scan.started_at === null) return 'skipped'
  return scan.status === 'completed' ? 'done' : scan.status
}
