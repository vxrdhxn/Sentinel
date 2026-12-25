import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { renderAt } from '../test/render.tsx'

const broken = vi.hoisted(() => ({ rules: true, login: true }))

vi.mock('./RulesPage.tsx', () => ({
  RulesPage: () => {
    if (broken.rules) throw new Error('secret internal detail')
    return <h1>Rules</h1>
  },
}))

vi.mock('./LoginPage.tsx', () => ({
  LoginPage: () => {
    if (broken.login) throw new Error('secret internal detail')
    return <h1>Login</h1>
  },
}))

beforeEach(() => {
  broken.rules = true
  broken.login = true
  // React and the router both report the error we throw on purpose.
  vi.spyOn(console, 'error').mockReturnValue(undefined)
})

describe('a page that breaks', () => {
  it('keeps the navigation and hides the error details', () => {
    renderAt('/rules')

    expect(screen.getByRole('alert')).toHaveTextContent('The lamp went out.')
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument()
    expect(screen.queryByText(/secret internal detail/)).not.toBeInTheDocument()
  })

  it('opens the page again without signing the user out', async () => {
    const { router, user } = renderAt('/rules?page=2', { state: { kept: true } })
    broken.rules = false

    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'Rules' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(router.state.location).toMatchObject({
      pathname: '/rules',
      search: '?page=2',
      state: { kept: true },
    })
  })

  it('lets the user leave for a working page', async () => {
    const { user } = renderAt('/rules')

    await user.click(screen.getByRole('link', { name: 'Go to dashboard' }))

    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
  })

  it('fills the screen on signed-out pages', () => {
    renderAt('/login', { as: null })

    expect(screen.getByRole('main')).toContainElement(screen.getByRole('alert'))
    expect(screen.queryByRole('navigation', { name: 'Main' })).not.toBeInTheDocument()
  })
})
