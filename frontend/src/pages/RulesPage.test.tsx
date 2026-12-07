import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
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

    await user.click(within(table).getByRole('button', { name: `Enable ${RULE.id}` }))
    expect(await within(table).findByText('Enabled')).toBeInTheDocument()

    await user.click(within(table).getByRole('button', { name: `Delete ${RULE.id}` }))
    await waitFor(() => {
      expect(screen.getByText('No custom rules')).toBeInTheDocument()
    })
  })

  it('shows the permission error for non-admins', async () => {
    db.rules.push({ ...RULE })
    const { user } = renderAt('/rules', { as: 'analyst' })
    const table = await findTable()

    await user.click(within(table).getByRole('button', { name: `Disable ${RULE.id}` }))

    expect(await within(table).findByRole('alert')).toHaveTextContent('Insufficient permissions')
  })
})
