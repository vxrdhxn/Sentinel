import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { renderAt } from '../test/render.tsx'

function storedKey(name: string, owner = 'admin@sentinel.dev') {
  return {
    id: `40000000-0000-4000-8000-00000000000${String(db.apiKeys.length + 1)}`,
    name,
    prefix: 'snt_AbCdEfGh',
    created_at: '2026-12-01T10:00:00Z',
    expires_at: null,
    last_used_at: null,
    owner,
    key: `snt_AbCdEfGh${name}`,
  }
}

describe('ApiKeysPage', () => {
  it('explains what keys are for when there are none', async () => {
    renderAt('/api-keys')

    expect(await screen.findByText('No API keys')).toBeInTheDocument()
  })

  it('creates a key, shows it once, then lists it without the key', async () => {
    const { user } = renderAt('/api-keys', { as: 'viewer' })
    await screen.findByText('No API keys')

    await user.click(screen.getByRole('button', { name: 'Create key' }))
    const form = within(screen.getByRole('form', { name: 'Create API key' }))
    await user.type(form.getByLabelText('Name'), 'CI pipeline')
    await user.selectOptions(form.getByLabelText('Expires after'), '30 days')
    await user.click(form.getByRole('button', { name: 'Create key' }))

    const panel = within(await screen.findByRole('region', { name: 'New API key' }))
    const key = db.apiKeys[0]?.key ?? ''
    expect(key).toMatch(/^snt_/)
    expect(panel.getByLabelText('API key')).toHaveValue(key)
    expect(db.apiKeys[0]?.owner).toBe('viewer@sentinel.dev')
    expect(db.apiKeys[0]?.expires_at).not.toBeNull()

    await user.click(panel.getByRole('button', { name: 'Copy' }))
    expect(await panel.findByText('Copied to the clipboard.')).toBeInTheDocument()
    expect(await navigator.clipboard.readText()).toBe(key)

    await user.click(panel.getByRole('button', { name: 'Done' }))
    const table = await screen.findByRole('table', { name: 'API keys' })
    expect(within(table).getByRole('rowheader', { name: 'CI pipeline' })).toBeInTheDocument()
    expect(within(table).getByText(`${key.slice(0, 12)}…`)).toBeInTheDocument()
    expect(screen.queryByText(key)).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'New API key' })).not.toBeInTheDocument()
  })

  it('shows a validation error on the name', async () => {
    const { user } = renderAt('/api-keys')
    await screen.findByText('No API keys')

    await user.click(screen.getByRole('button', { name: 'Create key' }))
    const form = within(screen.getByRole('form', { name: 'Create API key' }))
    await user.type(form.getByLabelText('Name'), '   ')
    await user.click(form.getByRole('button', { name: 'Create key' }))

    expect(await form.findByText('Name must not be blank')).toBeInTheDocument()
    expect(db.apiKeys).toHaveLength(0)
  })

  it('lists only your own keys and revokes one', async () => {
    db.apiKeys.push(storedKey('deploy'), storedKey('theirs', 'analyst@sentinel.dev'))
    const { user } = renderAt('/api-keys')
    const table = await screen.findByRole('table', { name: 'API keys' })

    expect(within(table).queryByText('theirs')).not.toBeInTheDocument()
    expect(within(table).getAllByText('Never')).toHaveLength(2)

    await user.click(within(table).getByRole('button', { name: 'Revoke deploy' }))

    await waitFor(() => {
      expect(screen.getByText('No API keys')).toBeInTheDocument()
    })
    expect(db.apiKeys.map((item) => item.name)).toEqual(['theirs'])
  })

  it('marks expired keys', async () => {
    db.apiKeys.push({ ...storedKey('old'), expires_at: '2026-01-02T00:00:00Z' })
    renderAt('/api-keys')

    const table = await screen.findByRole('table', { name: 'API keys' })

    expect(within(table).getByText(/^Expired /)).toBeInTheDocument()
  })
})
