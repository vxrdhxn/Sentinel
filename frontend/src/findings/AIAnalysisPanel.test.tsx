import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { renderAt } from '../test/render.tsx'

const FINDING = '00000000-0000-4000-8000-000000000001'

describe('AIAnalysisPanel', () => {
  it('is hidden while AI analysis is off', async () => {
    renderAt(`/findings/${FINDING}`)

    await screen.findByRole('region', { name: 'Context' })
    expect(screen.queryByRole('region', { name: 'AI assessment' })).not.toBeInTheDocument()
  })

  it('asks the provider and shows the assessment', async () => {
    db.aiEnabled = true
    const { user } = renderAt(`/findings/${FINDING}`, { as: 'analyst' })
    const panel = within(await screen.findByRole('region', { name: 'AI assessment' }))
    expect(panel.getByText(/^Claude can assess.*never the secret value/)).toBeInTheDocument()

    await user.click(panel.getByRole('button', { name: 'Analyze with AI' }))

    expect(await panel.findByText('Likely a real credential')).toBeInTheDocument()
    expect(panel.getByRole('list', { name: 'Suggested steps' })).toHaveTextContent(
      'Rotate the credential',
    )
    expect(panel.getByText(/asked by analyst@sentinel.dev/)).toBeInTheDocument()
    expect(panel.getByRole('button', { name: 'Analyze again' })).toBeInTheDocument()
  })

  it('shows a stored assessment to viewers without the button', async () => {
    db.aiEnabled = true
    db.aiAnalyses.set(FINDING, {
      finding_id: FINDING,
      model: 'claude-opus-5-5',
      verdict: 'likely_false_positive',
      priority: 'low',
      summary: 'A sample key in documentation.',
      reasoning: 'file_context is documentation.',
      remediation_steps: ['Mark it as a false positive'],
      requested_by: 'analyst@sentinel.dev',
      input_tokens: 1,
      output_tokens: 1,
      created_at: '2026-12-10T09:00:00Z',
    })
    renderAt(`/findings/${FINDING}`, { as: 'viewer' })

    const panel = within(await screen.findByRole('region', { name: 'AI assessment' }))
    expect(await panel.findByText('Likely a false positive')).toBeInTheDocument()
    expect(panel.queryByRole('button')).not.toBeInTheDocument()
  })
})
