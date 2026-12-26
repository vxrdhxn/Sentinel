import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

const RULE = {
  id: 'acme-api-token',
  description: 'ACME internal API token',
  regex: 'acme_live_[A-Za-z0-9]{24}',
  keywords: ['acme_live_'],
  entropy: null,
  enabled: true,
  created_at: '2026-12-01T10:00:00Z',
  updated_at: '2026-12-01T10:00:00Z',
}

async function findTable() {
  return screen.findByRole('table', { name: 'Detection rules' })
}

describe('RulesPage', () => {
  it('explains that only built-in rules run when there are none', async () => {
    renderAt('/rules')

    expect(await screen.findByText('No custom rules')).toBeInTheDocument()
  })

  it('adds a rule and lists it', async () => {
    const { user } = renderAt('/rules')
    await screen.findByText('No custom rules')

    await user.click(screen.getByRole('button', { name: 'Add rule' }))
    const form = within(screen.getByRole('form', { name: 'Add rule' }))
    await user.type(form.getByLabelText('ID'), RULE.id)
    await user.type(form.getByLabelText('Description'), RULE.description)
    await user.type(form.getByLabelText('Regular expression'), 'acme_live_[[A-Za-z0-9]{{24}')
    await user.type(form.getByLabelText('Keywords (optional)'), 'acme_live_, acme')
    await user.click(form.getByRole('button', { name: 'Add rule' }))

    const table = await findTable()
    expect(within(table).getByRole('rowheader', { name: RULE.id })).toBeInTheDocument()
    expect(within(table).getByText(RULE.regex)).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Added acme-api-token.')
    expect(db.rules[0]?.keywords).toEqual(['acme_live_', 'acme'])
  })

  it('shows API validation errors on the field', async () => {
    const { user } = renderAt('/rules')
    await screen.findByText('No custom rules')

    await user.click(screen.getByRole('button', { name: 'Add rule' }))
    const form = within(screen.getByRole('form', { name: 'Add rule' }))
    await user.type(form.getByLabelText('ID'), 'lookahead')
    await user.type(form.getByLabelText('Description'), 'Bad')
    await user.type(form.getByLabelText('Regular expression'), '(?=x)abc')
    await user.click(form.getByRole('button', { name: 'Add rule' }))

    expect(await form.findByText('Invalid regex')).toBeInTheDocument()
    expect(db.rules).toHaveLength(0)
  })

  it('disables, enables and deletes a rule', async () => {
    db.rules.push({ ...RULE })
    const { user } = renderAt('/rules')
    const table = await findTable()

    await user.click(within(table).getByRole('button', { name: `Disable ${RULE.id}` }))
    expect(await within(table).findByText('Disabled')).toBeInTheDocument()
    expect(db.rules[0]?.enabled).toBe(false)
    expect(await screen.findByText('Disabled acme-api-token.')).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: `Enable ${RULE.id}` }))
    expect(await within(table).findByText('Enabled')).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: `Delete ${RULE.id}` }))
    expect(screen.getByRole('button', { name: 'Keep rule' })).toHaveFocus()
    expect(db.rules).toHaveLength(1)
    await user.click(screen.getByRole('button', { name: 'Delete rule' }))
    expect(await screen.findByText(/^Deleted acme-api-token/)).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('No custom rules')).toBeInTheDocument()
    })
  })

  it('rejects an entropy that is not a number instead of dropping it', async () => {
    const { user } = renderAt('/rules')
    await screen.findByText('No custom rules')
    await user.click(screen.getByRole('button', { name: 'Add rule' }))
    const form = within(screen.getByRole('form', { name: 'Add rule' }))
    await user.type(form.getByLabelText('ID'), RULE.id)
    await user.type(form.getByLabelText('Regular expression'), 'acme')
    await user.type(form.getByLabelText('Minimum entropy (optional)'), 'high')
    await user.click(form.getByRole('button', { name: 'Add rule' }))

    expect(form.getByText('Enter a number from 0 to 8.')).toBeInTheDocument()
    expect(db.rules).toHaveLength(0)
  })

  it('shows what else a match needs', async () => {
    db.rules.push({ ...RULE, entropy: 3.5 })
    renderAt('/rules')

    expect(
      within(await findTable()).getByText('Only in text with acme_live_, entropy 3.5 or more'),
    ).toBeInTheDocument()
  })

  it('shows rules to analysts without the actions they would be refused', async () => {
    db.rules.push({ ...RULE })
    renderAt('/rules', { as: 'analyst' })
    const table = await findTable()

    expect(within(table).queryByRole('button')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add rule' })).not.toBeInTheDocument()
  })

  it('says why the server refused a change', async () => {
    db.rules.push({ ...RULE })
    server.use(
      http.patch('*/api/v1/rules/:ruleId', () =>
        HttpResponse.json({ detail: 'Insufficient permissions' }, { status: 403 }),
      ),
    )
    const { user } = renderAt('/rules')
    const table = await findTable()

    await user.click(within(table).getByRole('button', { name: `Disable ${RULE.id}` }))

    expect(await within(table).findByRole('alert')).toHaveTextContent('Insufficient permissions')
  })
})
