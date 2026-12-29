import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { getAccessToken } from '../api/auth.ts'
import { MOCK_TOKENS } from '../mocks/auth.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

async function fillPasswords(
  user: ReturnType<typeof renderAt>['user'],
  current: string,
  next: string,
  confirm = next,
) {
  const form = within(screen.getByRole('form', { name: 'Change password' }))
  await user.type(form.getByLabelText('Current password'), current)
  await user.type(form.getByLabelText('New password'), next)
  await user.type(form.getByLabelText('Confirm new password'), confirm)
  await user.click(form.getByRole('button', { name: 'Change password' }))
  return form
}

describe('SettingsPage', () => {
  it('shows your account', () => {
    renderAt('/settings', { as: 'analyst' })

    const account = within(screen.getByRole('region', { name: 'Account' }))
    expect(account.getByText('analyst@sentinel.dev')).toBeInTheDocument()
    expect(account.getByText('Analyst')).toBeInTheDocument()
  })

  it.each([
    ['admin', 'Owner', /inviting people and choosing their roles/],
    ['personal', 'Personal account', /Only you can see your targets/],
  ] as const)('says what the account of %s is', (as, standing, reach) => {
    renderAt('/settings', { as })

    const account = within(screen.getByRole('region', { name: 'Account' }))
    expect(account.getByText(standing)).toBeInTheDocument()
    expect(account.getByText(reach)).toBeInTheDocument()
  })

  it('changes the password and keeps you signed in with the new token', async () => {
    const { user } = renderAt('/settings', { as: 'viewer' })

    await fillPasswords(user, 'sentinel-viewer', 'a-new-viewer-passphrase')

    expect(await screen.findByText('Password changed.')).toBeInTheDocument()
    expect(getAccessToken()).not.toBe(MOCK_TOKENS.viewer)
    expect(screen.getByLabelText('Current password')).toHaveValue('')

    const login = await fetch('/api/v1/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'viewer@sentinel.dev', password: 'a-new-viewer-passphrase' }),
    })
    expect(login.status).toBe(200)
  })

  it('reports a wrong current password', async () => {
    const { user } = renderAt('/settings', { as: 'viewer' })

    const form = await fillPasswords(user, 'not-my-password', 'a-new-viewer-passphrase')

    expect(await form.findByRole('alert')).toHaveTextContent('Current password is incorrect')
    expect(getAccessToken()).toBe(MOCK_TOKENS.viewer)
  })

  it('checks length and confirmation before sending', async () => {
    const { user } = renderAt('/settings', { as: 'viewer' })

    const form = await fillPasswords(user, 'sentinel-viewer', 'short')
    expect(form.getByText('Use at least 8 characters.')).toBeInTheDocument()

    await user.clear(form.getByLabelText('New password'))
    await user.clear(form.getByLabelText('Confirm new password'))
    await user.type(form.getByLabelText('New password'), 'long-enough-password')
    await user.type(form.getByLabelText('Confirm new password'), 'something-else-entirely')
    await user.click(form.getByRole('button', { name: 'Change password' }))

    expect(form.getByText('The passwords do not match.')).toBeInTheDocument()
    expect(getAccessToken()).toBe(MOCK_TOKENS.viewer)
  })

  it('shows the server configuration to admins, with secrets as set or not set', async () => {
    renderAt('/settings')

    const scans = await screen.findByRole('table', { name: 'Scans' })
    expect(within(scans).getByText('github.com, gitlab.com, bitbucket.org')).toBeInTheDocument()
    expect(within(scans).getByText('Set')).toBeInTheDocument()
    expect(within(scans).getByText('None')).toBeInTheDocument()
    const auth = screen.getByRole('table', { name: 'Authentication' })
    expect(within(auth).getByText('Not set')).toBeInTheDocument()
    expect(within(auth).getByText(/Using the development default/)).toBeInTheDocument()
    expect(within(auth).getByText('On')).toBeInTheDocument()
    expect(within(auth).getByText('1 hour')).toBeInTheDocument()
  })

  it('finds a setting by what it does or by its variable', async () => {
    const { user } = renderAt('/settings')
    const search = await screen.findByLabelText('Find a setting')
    expect(screen.getByText('10 settings')).toBeInTheDocument()

    await user.type(search, 'scan_work')
    expect(screen.getByText('1 of 10 settings')).toBeInTheDocument()
    expect(screen.getByRole('rowheader', { name: 'Clone directory' })).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: 'Authentication' })).not.toBeInTheDocument()

    await user.clear(search)
    await user.type(search, 'nothing like it')
    expect(screen.getByText('No setting matches “nothing like it”.')).toBeInTheDocument()
  })

  it('says why the configuration could not be loaded', async () => {
    server.use(
      http.get('*/api/v1/settings', () =>
        HttpResponse.json({ detail: 'Not allowed' }, { status: 403 }),
      ),
    )
    renderAt('/settings')

    expect(await screen.findByText('Could not load the server configuration')).toBeInTheDocument()
  })

  // A personal account is an admin of its own data, not of the server.
  it.each(['analyst', 'personal'] as const)('hides the server from %s', (as) => {
    renderAt('/settings', { as })

    expect(screen.queryByRole('region', { name: 'Server configuration' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Plugins' })).not.toBeInTheDocument()
  })

  it('lists plugins for admins, with problems', async () => {
    renderAt('/settings')

    const table = within(await screen.findByRole('table', { name: 'Plugins' }))
    expect(table.getByRole('rowheader', { name: 'dotenv' }).closest('tr')).toHaveTextContent(
      'Scanner from sentinel-plugin-example 0.1.0Loaded',
    )
    expect(table.getByText('import failed (ModuleNotFoundError)')).toBeInTheDocument()
    expect(table.getByText('Not installed')).toBeInTheDocument()
  })
})
