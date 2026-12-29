import { describe, expect, it } from 'vitest'

import { eventLabels, lastDelivery, splitUrl } from './format.ts'

describe('eventLabels', () => {
  it('lists events in the same order however they are stored', () => {
    expect(eventLabels(['scan.failed', 'scan.completed'])).toEqual([
      'A scan completes',
      'A scan fails',
    ])
  })
})

describe('splitUrl', () => {
  it('sets the host apart and keeps the port and the query', () => {
    expect(splitUrl('https://hooks.example.com:8443/in?team=a')).toEqual({
      host: 'hooks.example.com:8443',
      path: '/in?team=a',
    })
  })

  it('shows an address it cannot read as it is', () => {
    expect(splitUrl('not a url')).toEqual({ host: 'not a url', path: '' })
  })
})

describe('lastDelivery', () => {
  const never = { last_delivery_at: null, last_status_code: null, last_error: null }
  const sent = { ...never, last_delivery_at: '2026-12-20T10:00:00Z' }

  it('tells apart nothing sent, delivered and failed', () => {
    expect(lastDelivery(never).state).toBe('none')
    expect(lastDelivery({ ...sent, last_status_code: 204 })).toEqual({
      state: 'arrived',
      label: 'Delivered',
      detail: 'HTTP 204',
    })
    expect(lastDelivery({ ...sent, last_error: 'could not connect to the webhook' })).toEqual({
      state: 'failed',
      label: 'Failed',
      detail: 'Could not connect to the webhook',
    })
  })
})
