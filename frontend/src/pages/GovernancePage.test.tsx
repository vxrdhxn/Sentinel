import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

describe('GovernancePage', () => {
  it('offers the recommended policies when there are none, and evaluates them', async () => {
    const { user } = renderAt('/governance')

    await user.click(await screen.findByRole('button', { name: 'Add recommended policies' }))

    const card = within(await screen.findByRole('region', { name: 'No live credentials' }))
    expect(card.getByText('violation')).toHaveTextContent('1 violation')
    expect(card.getByRole('list', { name: 'No live credentials by source' })).toHaveTextContent(
      'Git: 1 of 5 open',
    )
    expect(
      card.getByRole('link', { name: 'payments-service: scripts/deploy.sh:3' }),
    ).toHaveAttribute('href', '/findings/00000000-0000-4000-8000-000000000002')
    expect(db.policies).toHaveLength(5)
    const met = db.policies.length - screen.getAllByText(/^violations?$/).length
    expect(screen.getByText(/of 5 policies met/)).toHaveTextContent(
      `${String(met)} of 5 policies met`,
    )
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
    expect(screen.getByRole('button', { name: 'Keep policy' })).toHaveFocus()
    expect(db.policies.some((policy) => policy.name === 'No live credentials')).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Delete policy' }))
    expect(await screen.findByText('Deleted No live credentials.')).toBeInTheDocument()
    await waitFor(() => {
      expect(db.policies.some((policy) => policy.name === 'No live credentials')).toBe(false)
    })
  })

  it('says why a policy could not be changed', async () => {
    const { user } = renderAt('/governance')
    await user.click(await screen.findByRole('button', { name: 'Add recommended policies' }))
    const card = within(await screen.findByRole('region', { name: 'No live credentials' }))
    server.use(
      http.patch('*/api/v1/governance/policies/:id', () =>
        HttpResponse.json({ detail: 'Policy not found' }, { status: 404 }),
      ),
    )

    await user.click(card.getByRole('button', { name: 'Disable No live credentials' }))

    expect(await card.findByRole('alert')).toBeInTheDocument()
  })

  it('shows a few violations first, and the rest when asked', async () => {
    const [first] = db.findings
    if (first === undefined) throw new Error('No sample finding')
    db.findings = Array.from({ length: 25 }, (_, i) => ({
      ...first,
      id: `finding-${String(i)}`,
      status: 'discovered' as const,
      liveness: 'active' as const,
    }))
    const { user } = renderAt('/governance')
    await user.click(await screen.findByRole('button', { name: 'Add recommended policies' }))
    const card = within(await screen.findByRole('region', { name: 'No live credentials' }))
    const list = within(card.getByRole('list', { name: 'No live credentials violations' }))
    expect(list.getAllByRole('link')).toHaveLength(5)

    await user.click(card.getByRole('button', { name: 'Show 15 more' }))

    expect(list.getAllByRole('link')).toHaveLength(20)
    expect(card.getByText('and 5 more')).toBeInTheDocument()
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
    expect(card.getByText('violation')).toHaveTextContent('1 violation')
    expect(screen.queryByRole('button', { name: 'Add policy' })).not.toBeInTheDocument()
    expect(card.queryByRole('button', { name: /Delete/ })).not.toBeInTheDocument()
  })
})
