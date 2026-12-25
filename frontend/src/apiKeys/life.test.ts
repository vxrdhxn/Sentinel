import { describe, expect, it } from 'vitest'

import { expiryDate, keyLife } from './life.ts'

const CREATED = '2026-12-01T00:00:00Z'
const EXPIRES = '2026-12-31T00:00:00Z'

function lifeAt(now: string, expires: string | null = EXPIRES) {
  return keyLife({ created_at: CREATED, expires_at: expires }, Date.parse(now))
}

describe('keyLife', () => {
  it('has no end for a key that does not expire', () => {
    expect(lifeAt('2030-01-01T00:00:00Z', null).state).toBe('unlimited')
  })

  it('says how long is left and what share of the whole that is', () => {
    expect(lifeAt('2026-12-16T00:00:00Z')).toEqual({
      state: 'active',
      share: 0.5,
      label: '15 days left',
    })
  })

  it('gives a new key all of its days', () => {
    expect(lifeAt('2026-12-01T00:00:05Z').label).toBe('30 days left')
  })

  it('points out a key in its last two weeks', () => {
    expect(lifeAt('2026-12-18T00:00:00Z')).toMatchObject({ state: 'soon', label: '13 days left' })
    expect(lifeAt('2026-12-30T00:00:00Z').label).toBe('1 day left')
    expect(lifeAt('2026-12-30T12:00:00Z').label).toBe('Less than a day left')
  })

  it('is over from the moment it expires', () => {
    expect(lifeAt(EXPIRES)).toEqual({ state: 'expired', share: 0, label: 'Expired' })
  })
})

describe('expiryDate', () => {
  it('counts whole days from now', () => {
    expect(expiryDate(30, Date.parse(CREATED))).toBe('2026-12-31T00:00:00.000Z')
  })
})
