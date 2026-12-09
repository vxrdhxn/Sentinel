import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderAt } from '../test/render.tsx'

// Seed data (src/mocks/data.ts): 1 and 4 share a value; 2 is history-only; 3 has no context.
const CONFIG = '00000000-0000-4000-8000-000000000001'
const HISTORY_ONLY = '00000000-0000-4000-8000-000000000002'
const NO_CONTEXT = '00000000-0000-4000-8000-000000000003'

async function contextPanel(id: string) {
  const view = renderAt(`/findings/${id}`)
  const panel = within(await screen.findByRole('region', { name: 'Context' }))
  return { ...view, panel }
}

describe('FindingContext', () => {
  it('shows the file type, presence and the commit that introduced it', async () => {
    const { panel } = await contextPanel(CONFIG)

    expect(panel.getByText('Configuration')).toBeInTheDocument()
    expect(panel.getByText('Yes, in the current code')).toBeInTheDocument()
    expect(panel.getByText('9f1c2d3e4b5a')).toBeInTheDocument()
    expect(panel.getByText(/by Dev One/)).toBeInTheDocument()
  })

  it('links the same secret found elsewhere', async () => {
    const { panel, user, router } = await contextPanel(CONFIG)

    expect(
      await panel.findByText(
        'The same value was found in 1 other place. Rotating it fixes all of them.',
        {
          exact: false,
        },
      ),
    ).toBeInTheDocument()
    const link = panel.getByRole('link', { name: 'infra-terraform: modules/iam/main.tf:44' })
    await user.click(link)

    expect(router.state.location.pathname).toBe('/findings/00000000-0000-4000-8000-000000000004')
    const next = within(await screen.findByRole('region', { name: 'Context' }))
    expect(await next.findByText('Infrastructure as code')).toBeInTheDocument()
    expect(next.getByText(/scored as high impact/)).toBeInTheDocument()
  })

  it('warns that a history-only secret still needs rotating', async () => {
    const { panel } = await contextPanel(HISTORY_ONLY)

    expect(panel.getByText(/Only in Git history/)).toBeInTheDocument()
    expect(panel.getByText(/rotate the credential/)).toBeInTheDocument()
    expect(await panel.findByText('Not found anywhere else.')).toBeInTheDocument()
  })

  it('suggests a rescan for findings recorded before context analysis', async () => {
    const { panel } = await contextPanel(NO_CONTEXT)

    expect(panel.getByText(/Rescan the target/)).toBeInTheDocument()
  })
})
