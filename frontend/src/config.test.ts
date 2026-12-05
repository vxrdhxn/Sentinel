import { describe, expect, it } from 'vitest'

import { resolveApiBaseUrl } from './config.ts'

describe('resolveApiBaseUrl', () => {
  it('falls back to the local backend when unset or blank', () => {
    expect(resolveApiBaseUrl(undefined)).toBe('http://localhost:8000')
    expect(resolveApiBaseUrl('   ')).toBe('http://localhost:8000')
  })

  it('strips trailing slashes', () => {
    expect(resolveApiBaseUrl('https://api.example.com//')).toBe('https://api.example.com')
  })

  it('treats / as the page origin, for a same-origin proxy', () => {
    expect(resolveApiBaseUrl('/')).toBe('')
  })
})
