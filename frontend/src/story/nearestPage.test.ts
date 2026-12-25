import { describe, expect, it } from 'vitest'

import { NAV_ITEMS } from '../layouts/navigation.ts'
import { nearestPage } from './nearestPage.ts'

describe('nearestPage', () => {
  it.each([
    ['/finding', 'Findings'],
    ['/Scan', 'Scans'],
    ['/findings/1/extra', 'Findings'],
    ['/api-key', 'API keys'],
    ['/webhoks', 'Webhooks'],
  ])('suggests a page for %s', (pathname, label) => {
    expect(nearestPage(pathname, NAV_ITEMS)?.label).toBe(label)
  })

  it.each(['/does-not-exist', '/', '/x', '/users'])('suggests nothing for %s', (pathname) => {
    expect(nearestPage(pathname, NAV_ITEMS)).toBeUndefined()
  })
})
