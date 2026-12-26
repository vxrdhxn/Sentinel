import { describe, expect, it } from 'vitest'

import type { ScanStatus } from '../api/types.ts'
import { outcomeOf, stagesOf } from './outcome.ts'

const scan: ScanStatus = {
  scan_id: 'scan',
  execution_id: 'execution',
  target_id: 'payments-service',
  status: 'completed',
  created_at: '2026-12-01T10:00:00Z',
  started_at: '2026-12-01T10:00:30Z',
  completed_at: '2026-12-01T10:02:00Z',
  failed_at: null,
  cancelled_at: null,
  finding_count: 1,
  error: null,
}

describe('outcomeOf', () => {
  it('leads with what a completed scan found', () => {
    expect(outcomeOf(scan)).toEqual({
      headline: '1 finding',
      note: 'Scan completed in 1m 30s.',
    })
    expect(outcomeOf({ ...scan, finding_count: 12 }).headline).toBe('12 findings')
    expect(outcomeOf({ ...scan, finding_count: 0 }).headline).toBe('No findings')
  })

  it('leaves out a duration it does not know', () => {
    expect(outcomeOf({ ...scan, started_at: null }).note).toBe('Scan completed.')
  })
})

describe('stagesOf', () => {
  const now = Date.parse('2026-12-01T10:01:30Z')

  it('shares the time between waiting and scanning', () => {
    const [wait, pass] = stagesOf(scan, now)
    expect(wait).toEqual({ label: 'Waited', state: 'done', duration: '30s', share: 0.25 })
    expect(pass).toEqual({ label: 'Scanned', state: 'done', duration: '1m 30s', share: 0.75 })
  })

  it('counts up to now while the scan is in progress', () => {
    const running: ScanStatus = { ...scan, status: 'running', completed_at: null }
    const [, pass] = stagesOf(running, now)
    expect(pass).toMatchObject({ label: 'Scanning', state: 'active', duration: '1m 00s' })
    expect(pass.share).toBeCloseTo(2 / 3)

    const pending: ScanStatus = { ...running, status: 'pending', started_at: null }
    expect(stagesOf(pending, now)).toEqual([
      { label: 'Waiting', state: 'active', duration: '1m 30s', share: 1 },
      { label: 'Scanning', state: 'ahead', duration: null, share: 0 },
    ])
  })

  it('gives no time to the scan when it was cancelled before it started', () => {
    const cancelled: ScanStatus = {
      ...scan,
      status: 'cancelled',
      started_at: null,
      completed_at: null,
      cancelled_at: '2026-12-01T10:00:10Z',
    }
    expect(stagesOf(cancelled, now)).toMatchObject([
      { state: 'done', duration: '10s', share: 1 },
      { state: 'skipped', duration: null, share: 0 },
    ])
  })
})
