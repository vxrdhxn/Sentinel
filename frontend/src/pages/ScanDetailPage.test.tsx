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
    expect(screen.getByRole('heading', { name: '3 findings' })).toBeInTheDocument()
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

  it('shows the pull request that started a scan and the status reported', async () => {
    db.platformChecks.set(COMPLETED, {
      platform: 'github',
      repository: 'acme/payments-service',
      branch: 'add-config',
      commit_sha: 'd'.repeat(40),
      pull_request: 5,
      state: 'failure',
      description: '1 open secret of high severity or above',
      reported_at: '2026-11-30T09:05:00Z',
      report_error: null,
    })
    renderAt(`/scans/${COMPLETED}`)

    const panel = within(await screen.findByRole('region', { name: 'GitHub check' }))
    expect(panel.getByText(/pull request #5 \(add-config\)/)).toBeInTheDocument()
    expect(panel.getByText('dddddddddddd')).toBeInTheDocument()
    expect(panel.getByText('Failed')).toBeInTheDocument()
    expect(panel.getByText(/1 open secret of high severity/)).toBeInTheDocument()
  })

  it('says when the platform refused the status', async () => {
    db.platformChecks.set(COMPLETED, {
      platform: 'gitlab',
      repository: 'acme/api',
      branch: 'main',
      commit_sha: 'e'.repeat(40),
      pull_request: null,
      state: 'success',
      description: 'No secrets found',
      reported_at: null,
      report_error: 'HTTP 401',
    })
    renderAt(`/scans/${COMPLETED}`)

    const panel = within(await screen.findByRole('region', { name: 'GitLab check' }))
    expect(panel.getByText(/push to main/)).toBeInTheDocument()
    expect(panel.getByRole('alert')).toHaveTextContent('HTTP 401')
  })

  it('shows no platform check for scans started in Sentinel', async () => {
    renderAt(`/scans/${COMPLETED}`)

    await screen.findByRole('heading', { level: 1 })
    expect(screen.queryByRole('region', { name: /check$/ })).not.toBeInTheDocument()
  })

  it('shows why a scan failed', async () => {
    renderAt(`/scans/${FAILED}`)

    expect(await screen.findByRole('alert')).toHaveTextContent('scanner execution failed')
    expect(screen.getByRole('heading', { name: 'Scan failed' })).toBeInTheDocument()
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

    expect(await screen.findByRole('heading', { name: 'Scanning…' })).toBeInTheDocument()
    expect(field('Status')).toHaveTextContent('Running')

    expect(
      await screen.findByRole('heading', { name: '3 findings' }, { timeout: 4000 }),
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

    expect(await screen.findByText('Its findings were not recorded.')).toBeInTheDocument()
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

    await screen.findByRole('heading', { name: '3 findings' })
    expect(screen.queryByRole('button', { name: 'Cancel scan' })).not.toBeInTheDocument()
  })

  it('lets a viewer read a scan but not cancel or repeat it', async () => {
    const running = db.scans.find((item) => item.scan_id === COMPLETED)
    if (running === undefined) throw new Error('missing seed scan')
    db.scans.push({ ...running, scan_id: 'viewed', status: 'pending', completed_at: null })
    renderAt('/scans/viewed', { as: 'viewer' })

    expect(await screen.findByRole('heading', { name: 'Scanning…' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancel scan' })).not.toBeInTheDocument()
    await screen.findByRole('heading', { name: '3 findings' }, { timeout: 6000 })
    expect(screen.getByRole('link', { name: /view findings/i })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Scan again' })).not.toBeInTheDocument()
  }, 10_000)

  it('opens the start form with the same target from Scan again', async () => {
    const { user } = renderAt(`/scans/${FAILED}`)

    await user.click(await screen.findByRole('link', { name: 'Scan again' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Scans' })).toBeInTheDocument()
    expect(await screen.findByRole('form', { name: /start/i })).toBeInTheDocument()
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

    expect(await screen.findByRole('heading', { name: '3 findings' })).toBeInTheDocument()
  })

  it('keeps Scans active in the navigation', async () => {
    renderAt(`/scans/${COMPLETED}`)

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Scans' })).toHaveAttribute('aria-current', 'page')
    await screen.findByRole('heading', { level: 1 })
  })
})
