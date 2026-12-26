import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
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
    expect(within(table).getByText('Does not expire')).toBeInTheDocument()
    expect(within(table).getByText('Never used')).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: 'Revoke deploy' }))
    const question = within(screen.getByRole('alertdialog', { name: 'Revoke deploy' }))
    expect(db.apiKeys).toHaveLength(2)
    await user.click(question.getByRole('button', { name: 'Revoke key' }))

    await waitFor(() => {
      expect(screen.getByText('No API keys')).toBeInTheDocument()
    })
    expect(db.apiKeys.map((item) => item.name)).toEqual(['theirs'])
    expect(screen.getByText('Revoked deploy.')).toBeInTheDocument()
  })

  it('keeps a key when the question is declined', async () => {
    db.apiKeys.push({ ...storedKey('deploy'), last_used_at: '2026-12-20T10:00:00Z' })
    const { user } = renderAt('/api-keys')

    const revoke = await screen.findByRole('button', { name: 'Revoke deploy' })
    await user.click(revoke)
    const question = within(screen.getByRole('alertdialog', { name: 'Revoke deploy' }))
    expect(question.getByText(/It was last used/)).toBeInTheDocument()
    await user.click(question.getByRole('button', { name: 'Keep key' }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(revoke).toHaveFocus()
    expect(db.apiKeys).toHaveLength(1)
  })

  it('shows why a key could not be revoked', async () => {
    db.apiKeys.push(storedKey('deploy'))
    server.use(
      http.delete('*/api/v1/api-keys/:keyId', () =>
        HttpResponse.json({ detail: 'API key not found' }, { status: 404 }),
      ),
    )
    const { user } = renderAt('/api-keys')

    await user.click(await screen.findByRole('button', { name: 'Revoke deploy' }))
    await user.click(screen.getByRole('button', { name: 'Revoke key' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('API key not found')
  })

  it('says when a key would stop working, and why one cannot be created', async () => {
    for (let count = 0; count < 25; count += 1) {
      db.apiKeys.push({ ...storedKey(`key ${String(count)}`), id: `key-${String(count)}` })
    }
    const { user } = renderAt('/api-keys')
    await screen.findByRole('table', { name: 'API keys' })

    await user.click(screen.getByRole('button', { name: 'Create key' }))
    const form = within(screen.getByRole('form', { name: 'Create API key' }))
    expect(form.getByText(/^Stops working on /)).toBeInTheDocument()
    await user.selectOptions(form.getByLabelText('Expires after'), 'Never')
    expect(form.getByText('Works until you revoke it.')).toBeInTheDocument()
    await user.type(form.getByLabelText('Name'), 'one more')
    await user.click(form.getByRole('button', { name: 'Create key' }))

    expect(await form.findByRole('alert')).toHaveTextContent('You already have 25 API keys')
  })

  it('warns before closing a key that was not copied', async () => {
    const { user } = renderAt('/api-keys')
    await screen.findByText('No API keys')
    await user.click(screen.getByRole('button', { name: 'Create key' }))
    const form = within(screen.getByRole('form', { name: 'Create API key' }))
    await user.type(form.getByLabelText('Name'), 'CI')
    await user.click(form.getByRole('button', { name: 'Create key' }))

    const panel = within(await screen.findByRole('region', { name: 'New API key' }))
    expect(panel.queryByRole('button', { name: 'Done' })).not.toBeInTheDocument()
    expect(panel.getByRole('button', { name: 'Close without copying' })).toBeInTheDocument()

    await user.click(panel.getByLabelText('API key'))
    await user.copy()
    expect(panel.getByRole('button', { name: 'Done' })).toBeInTheDocument()
  })

  it('marks expired keys', async () => {
    db.apiKeys.push({ ...storedKey('old'), expires_at: '2026-01-02T00:00:00Z' })
    renderAt('/api-keys')

    const table = await screen.findByRole('table', { name: 'API keys' })

    expect(within(table).getByText('Expired')).toBeInTheDocument()
  })
})
