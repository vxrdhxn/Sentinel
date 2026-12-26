import { describe, expect, it } from 'vitest'

import type { PolicyReport } from '../api/types.ts'
import { byUrgency, openFor } from './format.ts'

function report(name: string, violations: number): PolicyReport {
  return {
    policy: {
      id: name,
      name,
      kind: 'no_active_credentials',
      params: {},
      sources: [],
      enabled: true,
      description: '',
    },
    compliant: violations === 0,
    in_scope: 10,
    violations,
    by_source: [],
    sample: [],
  }
}

describe('byUrgency', () => {
  it('puts the most broken policy first and met ones last, by name', () => {
    const order = byUrgency([report('b', 0), report('few', 1), report('a', 0), report('many', 7)])
    expect(order.map((item) => item.policy.name)).toEqual(['many', 'few', 'a', 'b'])
  })
})

describe('openFor', () => {
  it('counts whole days', () => {
    const now = '2026-12-10T12:00:00Z'
    expect(openFor('2026-12-10T01:00:00Z', now)).toBe('open since today')
    expect(openFor('2026-12-09T11:00:00Z', now)).toBe('open 1 day')
    expect(openFor('2026-11-30T12:00:00Z', now)).toBe('open 10 days')
  })
})
