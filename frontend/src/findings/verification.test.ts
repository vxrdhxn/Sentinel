import { describe, expect, it } from 'vitest'

import { standingOf, verificationNote } from './verification.ts'

describe('where a finding stands', () => {
  it.each([
    ['discovered', null, 'exposed', null],
    ['confirmed', 'regressed', 'exposed', 'Came back'],
    ['confirmed', 'not_detected', 'quiet', 'Not in the last scan'],
    ['false_positive', null, 'quiet', null],
    ['remediated', null, 'quiet', 'Not proven yet'],
    ['remediated', 'verified', 'proven', 'Proven gone'],
  ] as const)('%s with verification %s is %s', (status, verification_status, standing, note) => {
    const finding = { status, verification_status }

    expect(standingOf(finding)).toBe(standing)
    expect(verificationNote(finding)).toBe(note)
  })
})
