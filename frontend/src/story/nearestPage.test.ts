import { describe, expect, it } from 'vitest'

import { navItemsFor } from '../layouts/navigation.ts'
import { MOCK_ACCOUNTS } from '../mocks/auth.ts'
import { nearestPage } from './nearestPage.ts'

const PAGES = navItemsFor(MOCK_ACCOUNTS.admin.user)

describe('nearestPage', () => {
  it.each([
    ['/finding', 'Findings'],
    ['/Scan', 'Scans'],
    ['/findings/1/extra', 'Findings'],
    ['/api-key', 'API keys'],
    ['/webhoks', 'Webhooks'],
  ])('suggests a page for %s', (pathname, label) => {
    expect(nearestPage(pathname, PAGES)?.label).toBe(label)
  })

  it.each(['/does-not-exist', '/', '/x', '/users'])('suggests nothing for %s', (pathname) => {
    expect(nearestPage(pathname, PAGES)).toBeUndefined()
  })
})
