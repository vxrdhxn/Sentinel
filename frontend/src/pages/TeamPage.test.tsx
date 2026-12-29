import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'

import { getAccessToken } from '../api/auth.ts'
import { createMockInvite, findAccount, mockInvites, MOCK_ACCOUNTS } from '../mocks/auth.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

const ANALYST = MOCK_ACCOUNTS.analyst.user.email
const VIEWER = MOCK_ACCOUNTS.viewer.user.email

async function people() {
  return within(await screen.findByRole('table', { name: 'People' }))
}

async function invitations() {
  return within(await screen.findByRole('table', { name: 'Open invitations' }))
}

describe('TeamPage', () => {
  it('lists the team, its owner first and with nothing to change', async () => {
    renderAt('/team')

    const table = await people()
    const names = table.getAllByRole('rowheader').map((cell) => cell.textContent)
    expect(names).toEqual(['admin@sentinel.dev', ANALYST, VIEWER])
    const [owner] = table.getAllByRole('row').slice(1)
    if (owner === undefined) throw new Error('No owner')
    expect(within(owner).getByText('Owner')).toBeInTheDocument()
    expect(within(owner).queryByRole('combobox')).not.toBeInTheDocument()
    expect(within(owner).queryByRole('button')).not.toBeInTheDocument()
    // The personal account is nobody's teammate.
    expect(names).not.toContain('personal@sentinel.dev')
  })

  it('changes what someone may do', async () => {
    const { user } = renderAt('/team')
    const table = await people()

    await user.selectOptions(table.getByLabelText(`Role of ${VIEWER}`), 'Analyst')

    expect(await screen.findByText(`${VIEWER} is now Analyst.`)).toBeInTheDocument()
    expect(table.getByLabelText(`Role of ${VIEWER}`)).toHaveValue('analyst')
    expect(findAccount(VIEWER)?.user.role).toBe('analyst')
  })

  it('goes back to the old role when the change is refused', async () => {
    server.use(
      http.patch('*/api/v1/users/:id/role', () =>
        HttpResponse.json({ detail: 'User not found' }, { status: 404 }),
      ),
    )
    const { user } = renderAt('/team')
    const table = await people()

    await user.selectOptions(table.getByLabelText(`Role of ${VIEWER}`), 'Admin')

    expect(await table.findByRole('alert')).toHaveTextContent('User not found')
    expect(table.getByLabelText(`Role of ${VIEWER}`)).toHaveValue('viewer')
  })

  it('removes someone after asking', async () => {
    const { user } = renderAt('/team')
    const table = await people()

    await user.click(table.getByRole('button', { name: `Remove ${ANALYST}` }))
    const question = within(screen.getByRole('alertdialog', { name: `Remove ${ANALYST}` }))
    expect(question.getByText(/findings stay with the team/)).toBeInTheDocument()
    await user.click(question.getByRole('button', { name: 'Keep teammate' }))
    expect(findAccount(ANALYST)).toBeDefined()

    await user.click(table.getByRole('button', { name: `Remove ${ANALYST}` }))
    await user.click(screen.getByRole('button', { name: 'Remove teammate' }))

    expect(await screen.findByText(`Removed ${ANALYST}.`)).toBeInTheDocument()
    await waitFor(() => {
      expect(table.queryByRole('rowheader', { name: ANALYST })).not.toBeInTheDocument()
    })
    expect(findAccount(ANALYST)).toBeUndefined()
  })

  it('invites someone and shows the link once', async () => {
    const { user } = renderAt('/team')
    await people()
    expect(screen.queryByRole('table', { name: 'Open invitations' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Invite someone' }))
    const form = within(screen.getByRole('form', { name: 'Invite someone' }))
    await user.type(form.getByLabelText('Email'), 'sam@example.com')
    await user.selectOptions(form.getByLabelText('Role'), 'Analyst')
    expect(form.getByText(/Can also start scans/)).toBeInTheDocument()
    await user.click(form.getByRole('button', { name: 'Create invitation' }))

    expect(await screen.findByLabelText('Invitation link')).toHaveValue(
      `${window.location.origin}/join#token=mock-invite-1`,
    )
    const row = within(
      await invitations()
        .then((table) => table.findByRole('rowheader', { name: 'sam@example.com' }))
        .then((cell) => cell.closest('tr') ?? document.body),
    )
    expect(row.getByText('Analyst')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Close without copying' }))
    expect(screen.queryByLabelText('Invitation link')).not.toBeInTheDocument()
  })

  it.each([
    [ANALYST, 'This email already has an account; use another email'],
    ['nonsense', 'Invalid email address'],
  ])('says why %s cannot be invited', async (email, message) => {
    const { user } = renderAt('/team')

    await user.click(screen.getByRole('button', { name: 'Invite someone' }))
    await user.type(screen.getByLabelText('Email'), email)
    await user.click(screen.getByRole('button', { name: 'Create invitation' }))

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(mockInvites()).toEqual([])
  })

  it('withdraws an invitation after asking', async () => {
    createMockInvite('sam@example.com', 'viewer')
    const { user } = renderAt('/team')
    const table = await invitations()

    await user.click(
      table.getByRole('button', { name: 'Withdraw the invitation for sam@example.com' }),
    )
    await user.click(screen.getByRole('button', { name: 'Withdraw invitation' }))

    expect(
      await screen.findByText('Withdrew the invitation for sam@example.com.'),
    ).toBeInTheDocument()
    expect(mockInvites()).toEqual([])
  })

  it.each([
    ['analyst', 'Only the owner manages the team'],
    ['personal', 'This is a personal account'],
  ] as const)('has nothing for %s, and asks the server for nothing', (as, title) => {
    const asked = vi.fn()
    server.use(http.get('*/api/v1/users', asked), http.get('*/api/v1/invites', asked))
    renderAt('/team', { as })

    expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Invite someone' })).not.toBeInTheDocument()
    expect(asked).not.toHaveBeenCalled()
  })
})

describe('JoinPage', () => {
  async function join(user: ReturnType<typeof renderAt>['user'], confirm: string) {
    await user.type(await screen.findByLabelText('Password'), 'correct-horse-battery')
    await user.type(screen.getByLabelText('Confirm password'), confirm)
    await user.click(screen.getByRole('button', { name: 'Join the team' }))
  }

  it('creates the invited account and opens the team', async () => {
    const { token } = createMockInvite('sam@example.com', 'analyst')
    const { router, user } = renderAt(`/join#token=${token}`, { as: null })

    expect(await screen.findByText('Acme')).toBeInTheDocument()
    expect(screen.getByText('Analyst')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveValue('sam@example.com')
    await join(user, 'correct-horse-battery')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(router.state.location.hash).toBe('')
    expect(await screen.findByText('sam@example.com')).toBeInTheDocument()
    expect(mockInvites()).toEqual([])
  })

  it('checks the password before using the invitation up', async () => {
    const { token } = createMockInvite('sam@example.com', 'viewer')
    const { user } = renderAt(`/join#token=${token}`, { as: null })

    await join(user, 'something else')

    expect(screen.getByText('The passwords do not match.')).toBeInTheDocument()
    expect(mockInvites()).toHaveLength(1)
  })

  it('only logs in again when that was the part that failed', async () => {
    const { token } = createMockInvite('sam@example.com', 'viewer')
    server.use(http.post('*/api/v1/auth/login', () => HttpResponse.error(), { once: true }))
    const { router, user } = renderAt(`/join#token=${token}`, { as: null })

    await join(user, 'correct-horse-battery')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server')
    await user.click(screen.getByRole('button', { name: 'Join the team' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
  })

  it.each([
    ['/join#token=used', /already used, withdrawn or has expired/],
    ['/join', /This link is incomplete/],
  ])('says why %s does not work', async (path, message) => {
    renderAt(path, { as: null })

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(screen.queryByRole('button', { name: 'Join the team' })).not.toBeInTheDocument()
  })

  it('asks someone who is logged in to log out first', async () => {
    const { token } = createMockInvite('sam@example.com', 'viewer')
    const { router, user } = renderAt(`/join#token=${token}`, { as: 'personal' })
    expect(screen.getByText('personal@sentinel.dev')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Log out and continue' }))
    expect(getAccessToken()).toBeNull()
    await join(user, 'correct-horse-battery')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(await screen.findByText('sam@example.com')).toBeInTheDocument()
  })
})
