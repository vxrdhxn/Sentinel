import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { AccountName } from '../mocks/auth.ts'
import { renderAt } from '../test/render.tsx'

function mainNav() {
  return screen.getByRole('navigation', { name: 'Main' })
}

describe('navigation', () => {
  function pagesFor(as: AccountName) {
    renderAt('/', { as })
    return within(mainNav())
      .getAllByRole('link')
      .map((link) => link.textContent)
  }

  it('shows a link for every main route', () => {
    expect(pagesFor('admin')).toEqual([
      'Dashboard',
      'Targets',
      'Scans',
      'Findings',
      'Governance',
      'Rules',
      'API keys',
      'Webhooks',
      'Team',
      'Settings',
    ])
  })

  it.each(['analyst', 'viewer', 'personal'] as const)(
    'leaves the team page to its owner, not to %s',
    (as) => {
      expect(pagesFor(as)).not.toContain('Team')
    },
  )

  it('says whose data is on the page', () => {
    renderAt('/', { as: 'viewer' })

    const account = within(screen.getByRole('region', { name: 'Signed in as' }))
    expect(account.getByText('Acme')).toBeInTheDocument()
    expect(account.getByText('Viewer')).toBeInTheDocument()
  })

  it('has no team or role for a personal account', () => {
    renderAt('/', { as: 'personal' })

    const account = within(screen.getByRole('region', { name: 'Signed in as' }))
    expect(account.getByText('Personal account')).toBeInTheDocument()
    expect(account.queryByText('Admin')).not.toBeInTheDocument()
  })

  it.each([
    ['Dashboard', '/', 'Dashboard'],
    ['Targets', '/targets', 'Targets'],
    ['Scans', '/scans', 'Scans'],
    ['Findings', '/findings', 'Findings'],
  ])('navigates to %s', async (label, path, heading) => {
    const { router, user } = renderAt(path === '/' ? '/findings' : '/')

    await user.click(within(mainNav()).getByRole('link', { name: label }))

    expect(router.state.location.pathname).toBe(path)
    expect(screen.getByRole('heading', { level: 1, name: heading })).toBeInTheDocument()
  })

  it('marks only the current route as active', () => {
    renderAt('/scans')

    const nav = within(mainNav())
    expect(nav.getByRole('link', { name: 'Scans' })).toHaveAttribute('aria-current', 'page')
    expect(nav.getByRole('link', { name: 'Dashboard' })).not.toHaveAttribute('aria-current')
    expect(nav.getByRole('link', { name: 'Findings' })).not.toHaveAttribute('aria-current')
  })

  it('keeps Findings active on a finding detail page', () => {
    renderAt('/findings/abc-123')

    expect(within(mainNav()).getByRole('link', { name: 'Findings' })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })

  it('opens and closes the mobile menu', async () => {
    const { user } = renderAt('/')
    const toggle = screen.getByRole('button', { name: 'Menu' })

    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('navigation', { name: 'Mobile' })).not.toBeInTheDocument()

    await user.click(toggle)

    expect(screen.getByRole('button', { name: 'Close menu' })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    expect(screen.getByRole('navigation', { name: 'Mobile' })).toBeInTheDocument()
  })

  it('closes the mobile menu after navigating', async () => {
    const { router, user } = renderAt('/')

    await user.click(screen.getByRole('button', { name: 'Menu' }))
    const mobileNav = screen.getByRole('navigation', { name: 'Mobile' })
    await user.click(within(mobileNav).getByRole('link', { name: 'Targets' }))

    expect(router.state.location.pathname).toBe('/targets')
    expect(screen.queryByRole('navigation', { name: 'Mobile' })).not.toBeInTheDocument()
  })

  it('leads from the name to the welcome page, and back without signing in again', async () => {
    const { router, user } = renderAt('/findings')

    await user.click(screen.getByRole('link', { name: 'Sentinel' }))
    expect(router.state.location.pathname).toBe('/welcome')

    const [back] = screen.getAllByRole('link', { name: 'Open the dashboard' })
    if (back === undefined) throw new Error('No way back to the dashboard')
    await user.click(back)
    expect(router.state.location.pathname).toBe('/')
    expect(await screen.findByRole('heading', { level: 1, name: 'Dashboard' })).toBeInTheDocument()
  })

  it('provides a skip link to the main content', () => {
    renderAt('/')

    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute(
      'href',
      '#main-content',
    )
  })
})

describe('routing', () => {
  it('renders the finding detail page for the id in the URL', async () => {
    renderAt('/findings/00000000-0000-4000-8000-000000000001')

    expect(
      await screen.findByRole('heading', { level: 1, name: 'config/settings.py:12' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /back to findings/i })).toHaveAttribute(
      'href',
      '/findings',
    )
  })

  it('renders the login page without the app navigation', () => {
    renderAt('/login', { as: null })

    expect(screen.getByRole('heading', { name: 'Log in to Sentinel' })).toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: 'Main' })).not.toBeInTheDocument()
  })

  it.each(['/does-not-exist', '/targets/unknown/deep', '/findings/1/extra'])(
    'shows a 404 page for %s',
    (path) => {
      renderAt(path)

      expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Go to dashboard' })).toHaveAttribute('href', '/')
      expect(mainNav()).toBeInTheDocument()
    },
  )
})
