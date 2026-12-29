import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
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
    await user.click(form.getByLabelText('A scan fails'))
    await user.click(form.getByRole('button', { name: 'Add webhook' }))

    const panel = within(await screen.findByRole('region', { name: 'Webhook secret' }))
    const secret = db.webhooks[0]?.secret ?? ''
    expect(secret).toMatch(/^whsec_/)
    expect(panel.getByLabelText('Signing secret')).toHaveValue(secret)
    expect(db.webhooks[0]?.events).toEqual(['scan.completed'])

    await user.click(panel.getByRole('button', { name: 'Close without copying' }))
    const table = await findTable()
    expect(within(table).getByRole('rowheader', { name: 'Security channel' })).toBeInTheDocument()
    expect(within(table).getByText('A scan completes')).toBeInTheDocument()
    expect(within(table).getByText('Nothing sent yet')).toBeInTheDocument()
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
    expect(await within(table).findByText('HTTP 200')).toBeInTheDocument()
    expect(within(table).getByText('Delivered')).toBeInTheDocument()
    expect(screen.getByText('The test to Chat was delivered.')).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: 'Send test to Broken' }))
    expect(
      await within(table).findByText('The webhook responded with HTTP 503'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('The test to Broken failed. The webhook responded with HTTP 503.'),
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
    const question = within(screen.getByRole('alertdialog', { name: 'Delete Chat' }))
    expect(db.webhooks).toHaveLength(1)
    await user.click(question.getByRole('button', { name: 'Delete webhook' }))
    await waitFor(() => {
      expect(screen.getByText('No webhooks')).toBeInTheDocument()
    })
    expect(screen.getByText('Deleted Chat.')).toBeInTheDocument()
  })

  it('keeps a webhook when the question is declined', async () => {
    db.webhooks.push(storedWebhook('Chat'))
    const { user } = renderAt('/webhooks')

    const remove = await screen.findByRole('button', { name: 'Delete Chat' })
    await user.click(remove)
    await user.click(screen.getByRole('button', { name: 'Keep webhook' }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(remove).toHaveFocus()
    expect(db.webhooks).toHaveLength(1)
  })

  it('shows why a test could not be sent', async () => {
    db.webhooks.push(storedWebhook('Chat'))
    server.use(
      http.post('*/api/v1/webhooks/:webhookId/test', () =>
        HttpResponse.json({ detail: 'Webhook not found' }, { status: 404 }),
      ),
    )
    const { user } = renderAt('/webhooks')

    await user.click(await screen.findByRole('button', { name: 'Send test to Chat' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Webhook not found')
  })

  it('asks for at least one event', async () => {
    const { user } = renderAt('/webhooks')
    await screen.findByText('No webhooks')

    await user.click(screen.getByRole('button', { name: 'Add webhook' }))
    const form = within(screen.getByRole('form', { name: 'Add webhook' }))
    await user.type(form.getByLabelText('Name'), 'Chat')
    await user.type(form.getByLabelText('URL'), 'https://hooks.example.com/in')
    await user.click(form.getByLabelText('A scan completes'))
    await user.click(form.getByLabelText('A scan fails'))
    await user.click(form.getByRole('button', { name: 'Add webhook' }))

    expect(await form.findByText('Choose at least one event.')).toBeInTheDocument()
    expect(db.webhooks).toHaveLength(0)
  })

  it('tells non-admins they cannot manage webhooks', async () => {
    renderAt('/webhooks', { as: 'analyst' })

    expect(await screen.findByText('Could not load webhooks')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add webhook' })).not.toBeInTheDocument()
  })
})
