import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { renderAt } from '../test/render.tsx'

let nextId = 0

function storedWebhook(name: string, url = 'https://hooks.example.com/in') {
  nextId += 1
  return {
    id: `40000000-0000-4000-8000-${String(900 + nextId).padStart(12, '0')}`,
    name,
    url,
    events: ['scan.completed' as const],
    enabled: true,
    created_at: '2026-12-01T10:00:00Z',
    last_delivery_at: null,
    last_status_code: null,
    last_error: null,
    secret: 'whsec_stored',
  }
}

async function findTable() {
  return screen.findByRole('table', { name: 'Webhooks' })
}

describe('WebhooksPage', () => {
  it('explains webhooks when there are none', async () => {
    renderAt('/webhooks')

    expect(await screen.findByText('No webhooks')).toBeInTheDocument()
  })

  it('adds a webhook, shows its secret once, then lists it', async () => {
    const { user } = renderAt('/webhooks')
    await screen.findByText('No webhooks')

    await user.click(screen.getByRole('button', { name: 'Add webhook' }))
    const form = within(screen.getByRole('form', { name: 'Add webhook' }))
    await user.type(form.getByLabelText('Name'), 'Security channel')
    await user.type(form.getByLabelText('URL'), 'https://hooks.example.com/sentinel')
    await user.click(form.getByLabelText('Scan failed'))
    await user.click(form.getByRole('button', { name: 'Add webhook' }))

    const panel = within(await screen.findByRole('region', { name: 'Webhook secret' }))
    const secret = db.webhooks[0]?.secret ?? ''
    expect(secret).toMatch(/^whsec_/)
    expect(panel.getByLabelText('Signing secret')).toHaveValue(secret)
    expect(db.webhooks[0]?.events).toEqual(['scan.completed'])

    await user.click(panel.getByRole('button', { name: 'Done' }))
    const table = await findTable()
    expect(within(table).getByRole('rowheader', { name: 'Security channel' })).toBeInTheDocument()
    expect(within(table).getByText('Scan completed')).toBeInTheDocument()
    expect(within(table).getByText('Never')).toBeInTheDocument()
    expect(screen.queryByText(secret)).not.toBeInTheDocument()
  })

  it('shows URL validation errors on the field', async () => {
    const { user } = renderAt('/webhooks')
    await screen.findByText('No webhooks')

    await user.click(screen.getByRole('button', { name: 'Add webhook' }))
    const form = within(screen.getByRole('form', { name: 'Add webhook' }))
    await user.type(form.getByLabelText('Name'), 'Internal')
    await user.type(form.getByLabelText('URL'), 'http://10.0.0.5/hook')
    await user.click(form.getByRole('button', { name: 'Add webhook' }))

    expect(await form.findByText('Webhook URL must use https')).toBeInTheDocument()
    expect(db.webhooks).toHaveLength(0)
  })

  it('sends a test and shows the result', async () => {
    db.webhooks.push(storedWebhook('Chat'), storedWebhook('Broken', 'https://down.example.com/x'))
    const { user } = renderAt('/webhooks')
    const table = await findTable()

    await user.click(within(table).getByRole('button', { name: 'Send test to Chat' }))
    expect(await within(table).findByText(/^Delivered .* \(HTTP 200\)$/)).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: 'Send test to Broken' }))
    expect(
      await within(table).findByText(/^Failed .*: the webhook responded with HTTP 503$/),
    ).toBeInTheDocument()
  })

  it('disables and deletes a webhook', async () => {
    db.webhooks.push(storedWebhook('Chat'))
    const { user } = renderAt('/webhooks')
    const table = await findTable()

    await user.click(within(table).getByRole('button', { name: 'Disable Chat' }))
    expect(await within(table).findByText('Disabled')).toBeInTheDocument()
    expect(db.webhooks[0]?.enabled).toBe(false)

    await user.click(within(table).getByRole('button', { name: 'Delete Chat' }))
    await waitFor(() => {
      expect(screen.getByText('No webhooks')).toBeInTheDocument()
    })
  })

  it('tells non-admins they cannot manage webhooks', async () => {
    renderAt('/webhooks', { as: 'analyst' })

    expect(await screen.findByText('Could not load webhooks')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add webhook' })).not.toBeInTheDocument()
  })
})
