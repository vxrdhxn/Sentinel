import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { db } from '../mocks/data.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

async function findTable() {
  return screen.findByRole('table', { name: 'Targets' })
}

function rowFor(table: HTMLElement, id: string) {
  const header = within(table).getByRole('rowheader', { name: id })
  const row = header.closest('tr')
  if (row === null) throw new Error(`No row for ${id}`)
  return within(row)
}

function form() {
  return within(screen.getByRole('form', { name: 'Add target' }))
}

async function openForm(user: ReturnType<typeof renderAt>['user']) {
  await findTable()
  await user.click(screen.getByRole('button', { name: 'Add target' }))
  return form()
}

describe('TargetsPage', () => {
  it('lists targets from the API', async () => {
    renderAt('/targets')

    const table = await findTable()
    expect(within(table).getAllByRole('row')).toHaveLength(4) // header + 3 targets

    const payments = rowFor(table, 'payments-service')
    expect(payments.getByText('GitHub')).toBeInTheDocument()
    expect(payments.getByText('https://github.com/acme/payments-service.git')).toBeInTheDocument()
    expect(payments.getByText('branch main')).toBeInTheDocument()
    expect(payments.getByRole('link', { name: 'Start scan of payments-service' })).toHaveAttribute(
      'href',
      '/scans?target=payments-service',
    )
    const count = db.findings.filter((f) => f.repository === 'payments-service').length
    expect(
      await payments.findByRole('link', {
        name: `${String(count)} findings for payments-service`,
      }),
    ).toHaveAttribute('href', '/findings?target=payments-service')

    const sandbox = rowFor(table, 'local-sandbox')
    expect(sandbox.getByText('Generic Git')).toBeInTheDocument()
    expect(sandbox.queryByText(/branch/)).not.toBeInTheDocument()
  })

  it('shows a loading state first', () => {
    renderAt('/targets')

    expect(screen.getByText('Loading targets…')).toBeInTheDocument()
  })

  it('shows a safe error with a working retry', async () => {
    server.use(
      http.get('*/api/v1/targets', () => HttpResponse.json({ detail: 'db' }, { status: 500 }), {
        once: true,
      }),
    )
    const { user } = renderAt('/targets')

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not load targets')
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))

    expect(await findTable()).toBeInTheDocument()
  })

  it('shows an empty state that opens the form', async () => {
    db.targets = []
    const { user } = renderAt('/targets')

    expect(await screen.findByRole('heading', { name: 'No targets yet' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Add your first target' }))

    expect(screen.getByRole('form', { name: 'Add target' })).toBeInTheDocument()
  })
})

describe('what each role is offered', () => {
  it('lets analysts scan but not change targets', async () => {
    renderAt('/targets', { as: 'analyst' })
    const table = await findTable()

    expect(within(table).getAllByRole('link', { name: /^Start scan of/ })).toHaveLength(3)
    expect(screen.queryByRole('button', { name: /Add|Edit|Delete/ })).not.toBeInTheDocument()
  })

  it('lets viewers only look', async () => {
    renderAt('/targets', { as: 'viewer' })
    const table = await findTable()

    expect(within(table).queryByRole('link', { name: /Start scan/ })).not.toBeInTheDocument()
    expect(within(table).queryByRole('button')).not.toBeInTheDocument()
  })
})

describe('the last scan', () => {
  const scan = {
    scan_id: 'newest-scan',
    execution_id: 'newest-execution',
    target_id: 'payments-service',
    status: 'running' as const,
    created_at: '2027-01-01T10:00:00Z',
    started_at: '2027-01-01T10:00:00Z',
    completed_at: null,
    failed_at: null,
    cancelled_at: null,
    finding_count: 0,
    error: null,
  }

  it('links to the newest scan, and says when there was none', async () => {
    db.scans = [scan]
    renderAt('/targets')
    const table = await findTable()

    const link = await rowFor(table, 'payments-service').findByRole('link', {
      name: /^Last scan of payments-service: Running/,
    })
    expect(link).toHaveAttribute('href', '/scans/newest-scan')
    expect(rowFor(table, 'local-sandbox').getByText('Never scanned')).toBeInTheDocument()
  })

  it('does not say never when older scans were left out', async () => {
    server.use(
      http.get('*/api/v1/scans', () =>
        HttpResponse.json({ items: [scan], total: 300, limit: 200, offset: 0 }),
      ),
    )
    renderAt('/targets')
    const sandbox = rowFor(await findTable(), 'local-sandbox')

    expect(await sandbox.findByText(/^Not in the last/)).toBeInTheDocument()
    expect(sandbox.queryByText('Never scanned')).not.toBeInTheDocument()
  })

  it('counts findings again when a scan finishes', async () => {
    db.scans = [scan]
    db.findings = db.findings.filter((finding) => finding.repository !== 'local-sandbox')
    const { queryClient } = renderAt('/targets')
    const row = rowFor(await findTable(), 'local-sandbox')
    await row.findByRole('link', { name: '0 findings for local-sandbox' })
    await screen.findByRole('link', { name: /Running/ })
    const first = db.findings[0]
    if (first === undefined) throw new Error('No sample finding')

    db.findings = [...db.findings, { ...first, id: 'found-now', repository: 'local-sandbox' }]
    db.scans = [{ ...scan, status: 'completed', completed_at: '2027-01-01T10:01:00Z' }]
    await queryClient.invalidateQueries({ queryKey: ['scans'] })

    expect(
      await row.findByRole('link', { name: '1 finding for local-sandbox' }),
    ).toBeInTheDocument()
  })
})

describe('adding a target', () => {
  it('offers only repositories to an account without access to the server', async () => {
    const { user } = renderAt('/targets', { as: 'personal' })
    const f = await openForm(user)

    const providers = within(f.getByLabelText('Provider')).getAllByRole('option')
    expect(providers.map((option) => option.textContent)).toEqual([
      'Choose a provider…',
      'GitHub',
      'GitLab',
      'Bitbucket',
      'Generic Git',
    ])
    expect(f.getByLabelText('Repository URL')).toHaveAccessibleDescription(/public repository/)
  })

  it('registers a target and lists it', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'new-repo')
    await user.selectOptions(f.getByLabelText('Provider'), 'gitlab')
    await user.type(f.getByLabelText('Repository URL or path'), 'git@gitlab.com:acme/new-repo.git')
    await user.type(f.getByLabelText('Default branch (optional)'), 'develop')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    await waitFor(() => {
      expect(screen.queryByRole('form', { name: 'Add target' })).not.toBeInTheDocument()
    })
    expect(screen.getByText(/Added/)).toHaveTextContent('Added new-repo. Start a scan')
    expect(screen.getByRole('link', { name: 'Start a scan' })).toHaveAttribute(
      'href',
      '/scans?target=new-repo',
    )
    const row = rowFor(await findTable(), 'new-repo')
    expect(row.getByText('GitLab')).toBeInTheDocument()
    expect(row.getByText('branch develop')).toBeInTheDocument()
  })

  it('trims values and sends a blank branch as null', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), '  trimmed  ')
    await user.selectOptions(f.getByLabelText('Provider'), 'generic_git')
    await user.type(f.getByLabelText('Repository URL or path'), ' /srv/git/my repo ')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    await waitFor(() => {
      expect(db.targets.find((t) => t.id === 'trimmed')).toEqual({
        id: 'trimmed',
        provider: 'generic_git',
        url: '/srv/git/my repo',
        default_branch: null,
      })
    })
  })

  it('validates before sending and updates errors as the user types', async () => {
    let requests = 0
    server.use(
      http.post('*/api/v1/targets', () => {
        requests += 1
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.click(f.getByRole('button', { name: 'Add target' }))

    expect(f.getByText('Enter an ID.')).toBeInTheDocument()
    expect(f.getByText('Choose a provider.')).toBeInTheDocument()
    expect(f.getByText('Enter a repository URL or path.')).toBeInTheDocument()
    expect(f.getByLabelText('ID')).toHaveAttribute('aria-invalid', 'true')
    expect(requests).toBe(0)

    await user.type(f.getByLabelText('ID'), 'ok-id')
    expect(f.queryByText('Enter an ID.')).not.toBeInTheDocument()
    expect(f.getByLabelText('ID')).toHaveAttribute('aria-invalid', 'false')
  })

  it('rejects credentials in the URL without sending them', async () => {
    let requests = 0
    server.use(
      http.post('*/api/v1/targets', () => {
        requests += 1
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'leaky')
    await user.selectOptions(f.getByLabelText('Provider'), 'github')
    await user.type(f.getByLabelText('Repository URL or path'), 'https://ghp_token@github.com/a/b')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    expect(f.getByText('Do not include credentials or tokens in the URL.')).toBeInTheDocument()
    expect(requests).toBe(0)
  })

  it('shows a duplicate ID on the ID field', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'payments-service')
    await user.selectOptions(f.getByLabelText('Provider'), 'github')
    await user.type(f.getByLabelText('Repository URL or path'), 'https://github.com/acme/other.git')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    expect(await f.findByText('A target with this ID already exists.')).toBeInTheDocument()

    // Editing the field clears the server error.
    await user.type(f.getByLabelText('ID'), '-2')
    expect(f.queryByText('A target with this ID already exists.')).not.toBeInTheDocument()
  })

  it('shows validation errors from the API next to the field', async () => {
    server.use(
      http.post('*/api/v1/targets', () =>
        HttpResponse.json(
          {
            detail: [
              {
                loc: ['body', 'url'],
                msg: 'Value error, repository URL must include a host',
                type: 'value_error',
              },
            ],
          },
          { status: 422 },
        ),
      ),
    )
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'svc')
    await user.selectOptions(f.getByLabelText('Provider'), 'github')
    await user.type(f.getByLabelText('Repository URL or path'), 'https://github.com/a/b')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    expect(await f.findByText('Repository URL must include a host')).toBeInTheDocument()
  })

  it('explains when the server refuses the change', async () => {
    server.use(
      http.post('*/api/v1/targets', () =>
        HttpResponse.json({ detail: 'Insufficient permissions' }, { status: 403 }),
      ),
    )
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'svc')
    await user.selectOptions(f.getByLabelText('Provider'), 'github')
    await user.type(f.getByLabelText('Repository URL or path'), 'https://github.com/a/b')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    expect(await f.findByRole('alert')).toHaveTextContent('Insufficient permissions')
  })

  it('can be cancelled', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.click(f.getByRole('button', { name: 'Cancel' }))

    expect(screen.queryByRole('form', { name: 'Add target' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Add target' })).toBeInTheDocument()
  })
})

describe('editing a target', () => {
  it('saves changes and keeps the ID fixed', async () => {
    const { user } = renderAt('/targets')
    const table = await findTable()
    await user.click(
      rowFor(table, 'payments-service').getByRole('button', { name: 'Edit payments-service' }),
    )
    const f = within(screen.getByRole('form', { name: 'Edit target' }))

    expect(f.getByLabelText('ID')).toHaveAttribute('readonly')
    expect(f.getByLabelText('ID')).toHaveValue('payments-service')
    const url = f.getByLabelText('Repository URL or path')
    await user.clear(url)
    await user.type(url, 'https://github.com/acme/payments.git')
    await user.clear(f.getByLabelText('Default branch (optional)'))
    await user.click(f.getByRole('button', { name: 'Save changes' }))

    await waitFor(() => {
      expect(screen.queryByRole('form', { name: 'Edit target' })).not.toBeInTheDocument()
    })
    expect(screen.getByText(/^Saved/)).toHaveTextContent('Saved payments-service.')
    const row = rowFor(await findTable(), 'payments-service')
    expect(await row.findByText('https://github.com/acme/payments.git')).toBeInTheDocument()
    expect(db.targets.find((t) => t.id === 'payments-service')?.default_branch).toBeNull()
  })

  it('shows API validation errors on the field', async () => {
    server.use(
      http.patch('*/api/v1/targets/:targetId', () =>
        HttpResponse.json(
          {
            detail: [
              {
                type: 'value_error',
                loc: ['body', 'url'],
                msg: 'repository host is a local or private network address',
              },
            ],
          },
          { status: 422 },
        ),
      ),
    )
    const { user } = renderAt('/targets')
    await user.click(
      rowFor(await findTable(), 'payments-service').getByRole('button', {
        name: 'Edit payments-service',
      }),
    )
    const f = within(screen.getByRole('form', { name: 'Edit target' }))
    await user.click(f.getByRole('button', { name: 'Save changes' }))

    expect(
      await f.findByText('Repository host is a local or private network address'),
    ).toBeInTheDocument()
  })
})

describe('deleting a target', () => {
  it('asks for confirmation, then removes the target', async () => {
    const { user } = renderAt('/targets')
    const table = await findTable()
    await user.click(
      rowFor(table, 'local-sandbox').getByRole('button', { name: 'Delete local-sandbox' }),
    )
    const dialog = within(screen.getByRole('alertdialog', { name: 'Delete local-sandbox' }))
    expect(dialog.getByText(/findings are kept/i)).toBeInTheDocument()

    await user.click(dialog.getByRole('button', { name: 'Delete target' }))

    expect(await screen.findByText(/^Deleted/)).toHaveTextContent('Deleted local-sandbox.')
    await waitFor(() => {
      expect(
        within(table).queryByRole('rowheader', { name: 'local-sandbox' }),
      ).not.toBeInTheDocument()
    })
    expect(db.targets.some((t) => t.id === 'local-sandbox')).toBe(false)
  })

  it('can be kept', async () => {
    const { user } = renderAt('/targets')
    const table = await findTable()
    await user.click(
      rowFor(table, 'local-sandbox').getByRole('button', { name: 'Delete local-sandbox' }),
    )

    expect(screen.getByRole('button', { name: 'Keep target' })).toHaveFocus()
    await user.click(screen.getByRole('button', { name: 'Keep target' }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete local-sandbox' })).toHaveFocus()
    expect(db.targets.some((t) => t.id === 'local-sandbox')).toBe(true)
  })

  it('explains why a busy target cannot be deleted', async () => {
    db.scans.push({
      scan_id: 'busy-scan',
      execution_id: 'busy-execution',
      target_id: 'infra-terraform',
      status: 'running',
      created_at: '2026-12-01T10:00:00Z',
      started_at: '2026-12-01T10:00:00Z',
      completed_at: null,
      failed_at: null,
      cancelled_at: null,
      finding_count: 0,
      error: null,
    })
    const { user } = renderAt('/targets')
    await user.click(
      rowFor(await findTable(), 'infra-terraform').getByRole('button', {
        name: 'Delete infra-terraform',
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Delete target' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('pending or running scan')
    expect(db.targets.some((t) => t.id === 'infra-terraform')).toBe(true)
  })

  it('adds a Kubernetes cluster by context and namespaces', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'prod')
    await user.selectOptions(f.getByLabelText('Provider'), 'kubernetes')
    expect(f.queryByLabelText('Repository URL or path')).not.toBeInTheDocument()
    await user.type(f.getByLabelText('Kubeconfig context'), 'prod-cluster')
    await user.type(f.getByLabelText('Namespaces (optional)'), 'payments, web')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    const table = await findTable()
    await waitFor(() => {
      expect(rowFor(table, 'prod').getByText('Kubernetes cluster')).toBeInTheDocument()
    })
    expect(db.targets.find((item) => item.id === 'prod')?.url).toBe(
      'kubernetes://prod-cluster?namespaces=payments,web',
    )
  })

  it('checks the connection to a cluster', async () => {
    db.targets.push(
      {
        id: 'prod',
        provider: 'kubernetes',
        url: 'kubernetes://prod-cluster',
        default_branch: null,
      },
      { id: 'down', provider: 'kubernetes', url: 'kubernetes://unreachable', default_branch: null },
    )
    const { user } = renderAt('/targets')
    const table = await findTable()

    await user.click(
      rowFor(table, 'prod').getByRole('button', { name: 'Check connection to prod' }),
    )
    expect(await screen.findByText(/Connected to Kubernetes v1.31.0/)).toHaveTextContent(
      'covers 3 namespaces: default, payments, web',
    )

    await user.click(
      rowFor(table, 'down').getByRole('button', { name: 'Check connection to down' }),
    )
    expect(await screen.findByText(/Could not connect/)).toHaveTextContent('ConnectTimeoutError')
    expect(
      rowFor(table, 'payments-service').queryByRole('button', { name: /Check connection/ }),
    ).not.toBeInTheDocument()
  })

  it('adds an AWS account by profile, regions and buckets', async () => {
    const { user } = renderAt('/targets')
    const f = await openForm(user)

    await user.type(f.getByLabelText('ID'), 'prod-aws')
    await user.selectOptions(f.getByLabelText('Provider'), 'aws')
    expect(f.queryByLabelText('Repository URL or path')).not.toBeInTheDocument()
    await user.type(f.getByLabelText('AWS profile'), 'sentinel')
    await user.type(f.getByLabelText('Regions (optional)'), 'us-east-1')
    await user.type(f.getByLabelText('S3 buckets (optional)'), 'app-config')
    await user.click(f.getByRole('button', { name: 'Add target' }))

    const table = await findTable()
    await waitFor(() => {
      expect(rowFor(table, 'prod-aws').getByText('AWS account')).toBeInTheDocument()
    })
    expect(db.targets.find((item) => item.id === 'prod-aws')?.url).toBe(
      'aws://sentinel?regions=us-east-1&buckets=app-config',
    )
  })

  it('checks the connection to an AWS account', async () => {
    db.targets.push(
      { id: 'prod-aws', provider: 'aws', url: 'aws://sentinel', default_branch: null },
      { id: 'old-aws', provider: 'aws', url: 'aws://expired', default_branch: null },
    )
    const { user } = renderAt('/targets')
    const table = await findTable()

    await user.click(
      rowFor(table, 'prod-aws').getByRole('button', { name: 'Check connection to prod-aws' }),
    )
    const connected = await screen.findByText(/Connected to AWS account 123456789012/)
    expect(connected).toHaveTextContent('A scan reads Secrets Manager (us-east-1), S3 (3 buckets).')
    expect(connected).toHaveTextContent('No permission to read IAM.')

    await user.click(
      rowFor(table, 'old-aws').getByRole('button', { name: 'Check connection to old-aws' }),
    )
    expect(await screen.findByText(/Could not connect/)).toHaveTextContent('ExpiredToken')
  })
})
