import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { navItemsFor } from '../layouts/navigation.ts'
import { MOCK_ACCOUNTS } from '../mocks/auth.ts'
import { renderAt } from '../test/render.tsx'

function lines() {
  return within(screen.getByRole('list', { name: 'All pages' })).getAllByRole('listitem')
}

describe('NotFoundPage', () => {
  it('puts a mistyped address after the page it is closest to', () => {
    renderAt('/finding')

    const index = lines().findIndex((line) => line.textContent.includes('/finding'))
    expect(lines()[index - 1]).toHaveTextContent('FindingsClosest match')
  })

  it('puts any other address last, with no suggestion', () => {
    renderAt('/does-not-exist')

    expect(lines()).toHaveLength(navItemsFor(MOCK_ACCOUNTS.admin.user).length + 1)
    expect(lines().at(-1)).toHaveTextContent('/does-not-exist')
    expect(screen.queryByText('Closest match')).not.toBeInTheDocument()
  })
})
