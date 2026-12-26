import { describe, expect, it } from 'vitest'

import type { FindingEvent } from '../api/types.ts'
import { progressOf } from './progress.ts'

const FOUND = '2026-11-01T09:00:00Z'

function moved(to_status: FindingEvent['to_status'], created_at: string): FindingEvent {
  return {
    id: created_at,
    finding_id: 'finding',
    type: 'status_changed',
    actor: 'someone',
    comment: null,
    from_status: null,
    to_status,
    from_owner: null,
    to_owner: null,
    from_verification: null,
    to_verification: null,
    created_at,
  }
}

function finding(
  status: 'discovered' | 'confirmed' | 'false_positive' | 'remediated',
  verification_status: 'verified' | 'regressed' | 'not_detected' | null = null,
) {
  const verification_updated_at = verification_status === null ? null : '2026-11-09T09:00:00Z'
  return { status, verification_status, verification_updated_at, created_at: FOUND }
}

const states = (progress: ReturnType<typeof progressOf>) => progress.steps.map((step) => step.state)

describe('progressOf', () => {
  it('starts at found', () => {
    const progress = progressOf(finding('discovered'), [])

    expect(states(progress)).toEqual(['current', 'ahead', 'ahead', 'ahead'])
    expect(progress.steps[0]?.at).toBe(FOUND)
  })

  it('waits for a rescan after a fix', () => {
    const events = [moved('remediated', '2026-11-05'), moved('confirmed', '2026-11-03')]
    const progress = progressOf(finding('remediated'), events)

    expect(states(progress)).toEqual(['done', 'done', 'current', 'ahead'])
    expect(progress.steps[2]?.at).toBe('2026-11-05')
    expect(progress.needsRescan).toBe(true)
  })

  it('ends when a rescan proves the fix, and shows a step nobody took', () => {
    const progress = progressOf(finding('remediated', 'verified'), [
      moved('remediated', '2026-11-05'),
    ])

    expect(states(progress)).toEqual(['done', 'skipped', 'done', 'current'])
    expect(progress.needsRescan).toBe(false)
  })

  it('does not call a step skipped before the history has loaded', () => {
    expect(states(progressOf(finding('remediated'), undefined))[1]).toBe('done')
  })

  it('goes back to confirmed when the secret returns, without the old dates', () => {
    const events = [moved('confirmed', '2026-11-09'), moved('remediated', '2026-11-05')]
    const progress = progressOf(finding('confirmed', 'regressed'), events)

    expect(progress.headline).toBe('It came back.')
    expect(states(progress)).toEqual(['done', 'current', 'ahead', 'ahead'])
    expect(progress.steps[2]?.at).toBeNull()
    expect(progress.steps[3]?.at).toBeNull()
  })

  it('leaves the path for a false positive', () => {
    const progress = progressOf(finding('false_positive'), [moved('false_positive', '2026-11-02')])

    expect(progress.steps.map((step) => step.label)).toEqual(['Found', 'False positive'])
  })
})
