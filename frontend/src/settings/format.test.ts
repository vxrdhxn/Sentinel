import { describe, expect, it } from 'vitest'

import { MOCK_SERVER_SETTINGS } from '../mocks/data.ts'
import { countSettings, describeValue, roundDuration, searchSettings } from './format.ts'

describe('roundDuration', () => {
  it('uses the largest unit that fits exactly', () => {
    expect(roundDuration(3600)).toBe('1 hour')
    expect(roundDuration(5400)).toBe('90 minutes')
    expect(roundDuration(31536000)).toBe('365 days')
  })

  it('leaves short and uneven times alone', () => {
    expect(roundDuration(0)).toBeUndefined()
    expect(roundDuration(30)).toBeUndefined()
    expect(roundDuration(3601)).toBeUndefined()
  })
})

describe('describeValue', () => {
  const item = { name: 'X', label: 'X', secret: false }

  it('sets what is off or left out back', () => {
    for (const value of [false, null, '', []]) {
      expect(describeValue({ ...item, value }).tone).toBe('quiet')
    }
    expect(describeValue({ ...item, value: 0 })).toMatchObject({ text: '0', tone: 'plain' })
  })

  it('only calls a missing secret a problem when it is the signing secret', () => {
    const secret = { ...item, secret: true, value: false }
    expect(describeValue({ ...secret, name: 'GITLAB_TOKEN' }).tone).toBe('quiet')
    expect(describeValue({ ...secret, name: 'JWT_SECRET_KEY' }).tone).toBe('problem')
    expect(describeValue({ ...secret, name: 'JWT_SECRET_KEY', value: true }).tone).toBe('plain')
  })

  it('explains long times', () => {
    expect(describeValue({ ...item, name: 'HSTS_MAX_AGE_SECONDS', value: 86400 }).note).toBe(
      '1 day',
    )
    expect(describeValue({ ...item, name: 'MAX_FINDINGS_PER_SCAN', value: 3600 }).note).toBe(
      undefined,
    )
  })
})

describe('searchSettings', () => {
  const { sections } = MOCK_SERVER_SETTINGS

  it('matches every word, in the name, the label or the section', () => {
    const found = searchSettings(sections, ' scans  TOKEN ')
    expect(found.flatMap((section) => section.items.map((item) => item.name))).toEqual([
      'SCAN_REMOTE_TOKEN',
    ])
  })

  it('keeps everything when the search is empty, and nothing when it matches nothing', () => {
    expect(countSettings(searchSettings(sections, ' '))).toBe(countSettings(sections))
    expect(searchSettings(sections, 'zzz')).toEqual([])
  })
})
