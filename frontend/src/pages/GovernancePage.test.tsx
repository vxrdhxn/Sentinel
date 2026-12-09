import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { renderAt } from '../test/render.tsx'

describe('GovernancePage', () => {
  it('offers the recommended policies when there are none, and evaluates them', async () => {
    const { user } = renderAt('/governance')

    await user.click(await screen.findByRole('button', { name: 'Add recommended policies' }))

    const card = within(await screen.findByRole('region', { name: 'No live credentials' }))
    expect(card.getByText('1 violation')).toBeInTheDocument()
    expect(card.getByRole('list', { name: 'No live credentials by source' })).toHaveTextContent(
      'Git: 1 of 5 open',
    )
    expect(
      card.getByRole('link', { name: 'payments-service: scripts/deploy.sh:3' }),
    ).toHaveAttribute('href', '/findings/00000000-0000-4000-8000-000000000002')
    expect(db.policies).toHaveLength(5)
    expect(screen.getByText(/of 5 policies met/)).toBeInTheDocument()
  })

  it('adds a policy limited to some sources', async () => {
    const { user } = renderAt('/governance')
    await screen.findByText('No policies')

    await user.click(screen.getByRole('button', { name: 'Add policy' }))
    const form = within(screen.getByRole('form', { name: 'Add policy' }))
    await user.type(form.getByLabelText('Name'), 'Cluster owners')
    await user.selectOptions(form.getByLabelText('Rule'), 'ownership_required')
    await user.clear(form.getByLabelText('Owned within (days)'))
    await user.type(form.getByLabelText('Owned within (days)'), '0')
    await user.click(form.getByLabelText('Kubernetes'))
    await user.click(form.getByRole('button', { name: 'Add policy' }))

    const card = within(await screen.findByRole('region', { name: 'Cluster owners' }))
    expect(card.getByText('Kubernetes')).toBeInTheDocument()
    expect(card.getByText('Met')).toBeInTheDocument()
    expect(db.policies[0]).toMatchObject({
      kind: 'ownership_required',
      params: { days: 0 },
      sources: ['kubernetes'],
    })
  })

  it('disables, re-enables and deletes a policy', async () => {
    const { user } = renderAt('/governance')
    await user.click(await screen.findByRole('button', { name: 'Add recommended policies' }))
    await screen.findByRole('region', { name: 'No live credentials' })

    await user.click(screen.getByRole('button', { name: 'Disable No live credentials' }))
    const disabled = within(await screen.findByRole('region', { name: 'Disabled policies' }))
    await waitFor(() => {
      expect(screen.queryByRole('region', { name: 'No live credentials' })).not.toBeInTheDocument()
    })

    await user.click(disabled.getByRole('button', { name: 'Enable No live credentials' }))
    expect(await screen.findByRole('region', { name: 'No live credentials' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Delete No live credentials' }))
    await waitFor(() => {
      expect(db.policies.some((policy) => policy.name === 'No live credentials')).toBe(false)
    })
  })

  it('shows the report to viewers without management actions', async () => {
    db.policies.push({
      id: 'p1',
      name: 'No live credentials',
      kind: 'no_active_credentials',
      params: {},
      sources: [],
      enabled: true,
      description: 'No open finding is a credential its provider still accepts.',
    })
    renderAt('/governance', { as: 'viewer' })

    const card = within(await screen.findByRole('region', { name: 'No live credentials' }))
    expect(card.getByText('1 violation')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add policy' })).not.toBeInTheDocument()
    expect(card.queryByRole('button', { name: /Delete/ })).not.toBeInTheDocument()
  })
})
