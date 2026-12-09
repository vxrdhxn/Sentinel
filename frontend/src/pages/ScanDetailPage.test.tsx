import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

const COMPLETED = '20000000-0000-4000-8000-000000000001' // payments-service, 3 findings, 2 minutes
const FAILED = '20000000-0000-4000-8000-000000000003' // local-sandbox

function details() {
  return within(screen.getByRole('region', { name: 'Scan details' }))
}

function field(label: string) {
  const term = details().getByText(label, { selector: 'dt' })
  if (!(term.nextElementSibling instanceof HTMLElement)) throw new Error(`No value for ${label}`)
  return term.nextElementSibling
}

describe('ScanDetailPage', () => {
  it('shows a completed scan', async () => {
    renderAt(`/scans/${COMPLETED}`)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Scan of payments-service' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Scan completed with 3 findings.')).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Completed')
    expect(field('Findings')).toHaveTextContent('3')
    expect(field('Duration')).toHaveTextContent('2m 00s')
    expect(
      screen.getByRole('link', { name: 'View findings for payments-service' }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows the exposure the findings were scored with, and why', async () => {
    const scan = db.scans.find((item) => item.scan_id === COMPLETED)
    if (scan === undefined) throw new Error('missing seed scan')
    Object.assign(scan, {
      exposure: 'public',
      exposure_source: 'detected',
      exposure_reason: 'GitHub shows the repository publicly: anyone can read it.',
    })
    renderAt(`/scans/${COMPLETED}`)

    await screen.findByRole('heading', { level: 1 })
    expect(field('Exposure')).toHaveTextContent('Public (detected)')
    expect(field('Exposure')).toHaveTextContent('anyone can read it')
  })

  it('shows no exposure for a scan that has not run', async () => {
    renderAt(`/scans/${FAILED}`)

    await screen.findByRole('heading', { level: 1 })
    expect(field('Exposure')).toHaveTextContent('—')
  })

  it('shows why a scan failed', async () => {
    renderAt(`/scans/${FAILED}`)

    expect(await screen.findByRole('alert')).toHaveTextContent('scanner execution failed')
    expect(screen.getByText('Scan failed.')).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Failed')
    expect(field('Findings')).toHaveTextContent('—')
    expect(details().getByText('Failed', { selector: 'dt' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /view findings/i })).not.toBeInTheDocument()
  })

  it('polls a running scan until it finishes', async () => {
    db.scans.push({
      scan_id: 'pending-scan',
      execution_id: 'pending-execution',
      target_id: 'infra-terraform',
      status: 'pending',
      created_at: '2026-12-01T10:00:00Z',
      started_at: null,
      completed_at: null,
      failed_at: null,
      cancelled_at: null,
      finding_count: 0,
      error: null,
    })
    renderAt('/scans/pending-scan')

    expect(
      await screen.findByText('Scanning… this page updates automatically.'),
    ).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Running')

    expect(
      await screen.findByText('Scan completed with 3 findings.', {}, { timeout: 4000 }),
    ).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Completed')
  })

  it('cancels a pending scan', async () => {
    db.scans.push({
      scan_id: 'cancel-me',
      execution_id: 'cancel-me-execution',
      target_id: 'infra-terraform',
      status: 'pending',
      created_at: '2026-12-01T10:00:00Z',
      started_at: null,
      completed_at: null,
      failed_at: null,
      cancelled_at: null,
      finding_count: 0,
      error: null,
    })
    const user = userEvent.setup()
    renderAt('/scans/cancel-me')

    await user.click(await screen.findByRole('button', { name: 'Cancel scan' }))

    expect(
      await screen.findByText('Scan cancelled. Its findings were not recorded.'),
    ).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Cancelled')
    expect(details().getByText('Cancelled', { selector: 'dt' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancel scan' })).not.toBeInTheDocument()
  })

  it('shows why a cancel failed', async () => {
    db.scans.push({
      scan_id: 'cancel-conflict',
      execution_id: 'cancel-conflict-execution',
      target_id: 'infra-terraform',
      status: 'pending',
      created_at: '2026-12-01T10:00:00Z',
      started_at: null,
      completed_at: null,
      failed_at: null,
      cancelled_at: null,
      finding_count: 0,
      error: null,
    })
    server.use(
      http.post('*/api/v1/scans/:scanId/cancel', () =>
        HttpResponse.json(
          { detail: 'Scan cannot be cancelled: scan is already completed' },
          { status: 409 },
        ),
      ),
    )
    const user = userEvent.setup()
    renderAt('/scans/cancel-conflict')

    await user.click(await screen.findByRole('button', { name: 'Cancel scan' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Scan cannot be cancelled: scan is already completed',
    )
  })

  it('does not offer to cancel a finished scan', async () => {
    renderAt(`/scans/${COMPLETED}`)

    await screen.findByText('Scan completed with 3 findings.')
    expect(screen.queryByRole('button', { name: 'Cancel scan' })).not.toBeInTheDocument()
  })

  it('shows a not-found state', async () => {
    renderAt('/scans/unknown')

    expect(await screen.findByRole('heading', { name: 'Scan not found' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /back to scans/i })).toHaveAttribute('href', '/scans')
  })

  it('shows a safe error with a working retry', async () => {
    server.use(
      http.get('*/api/v1/scans/:id', () => HttpResponse.json({}, { status: 500 }), { once: true }),
    )
    const { user } = renderAt(`/scans/${COMPLETED}`)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not load this scan')
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))

    expect(await screen.findByText('Scan completed with 3 findings.')).toBeInTheDocument()
  })

  it('keeps Scans active in the navigation', async () => {
    renderAt(`/scans/${COMPLETED}`)

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Scans' })).toHaveAttribute('aria-current', 'page')
    await screen.findByRole('heading', { level: 1 })
  })
})
