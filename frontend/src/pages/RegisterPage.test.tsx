import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { getAccessToken } from '../api/auth.ts'
import { MOCK_ACCOUNTS } from '../mocks/auth.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

type User = ReturnType<typeof renderAt>['user']

async function fillIn(user: User, email: string, password: string, confirm = password) {
  await user.type(await screen.findByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Password'), password)
  await user.type(screen.getByLabelText('Confirm password'), confirm)
  await user.click(screen.getByRole('button', { name: 'Create account' }))
}

function registrationDisabled() {
  server.use(
    http.get('*/api/v1/auth/options', () => HttpResponse.json({ self_registration: false })),
  )
}

describe('register page', () => {
  it('creates a viewer account and signs it in', async () => {
    const { router, user } = renderAt('/register', { as: null })

    await fillIn(user, '  New.User@Example.com ', 'correct-horse-battery')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(await screen.findByText('new.user@example.com')).toBeInTheDocument()
    expect(getAccessToken()).not.toBeNull()
  })

  it('validates before sending', async () => {
    let requests = 0
    server.use(
      http.post('*/api/v1/auth/register', () => {
        requests += 1
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const { user } = renderAt('/register', { as: null })

    await fillIn(user, 'not-an-email', 'short', 'different')

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(screen.getByText('Use at least 8 characters.')).toBeInTheDocument()
    expect(screen.getByText('The passwords do not match.')).toBeInTheDocument()
    expect(requests).toBe(0)
  })

  it('says when the email is already taken', async () => {
    const { router, user } = renderAt('/register', { as: null })

    await fillIn(user, MOCK_ACCOUNTS.viewer.user.email, 'correct-horse-battery')

    expect(
      await screen.findByText('An account with this email already exists.'),
    ).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/register')
    expect(getAccessToken()).toBeNull()
  })

  it('shows API field errors next to the field', async () => {
    server.use(
      http.post('*/api/v1/auth/register', () =>
        HttpResponse.json(
          {
            detail: [
              {
                type: 'value_error',
                loc: ['body', 'email'],
                msg: 'Value error, Invalid email address',
              },
            ],
          },
          { status: 422 },
        ),
      ),
    )
    const { user } = renderAt('/register', { as: null })

    await fillIn(user, 'odd@example.com', 'correct-horse-battery')

    expect(await screen.findByText('Invalid email address')).toBeInTheDocument()
  })

  it('explains when self-registration is disabled', async () => {
    registrationDisabled()
    renderAt('/register', { as: null })

    expect(await screen.findByText(/Accounts are created by an administrator/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Create account' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
  })

  it('offers a retry when the options cannot be loaded', async () => {
    server.use(http.get('*/api/v1/auth/options', () => HttpResponse.error(), { once: true }))
    const { user } = renderAt('/register', { as: null })

    await user.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('button', { name: 'Create account' })).toBeInTheDocument()
  })

  it('says what each role can do, and which one is the first', () => {
    renderAt('/register', { as: null })
    const roles = within(screen.getByRole('list', { name: 'What each role can do' }))

    const cards = roles.getAllByRole('listitem').map((card) => card.textContent)
    expect(cards).toHaveLength(3)
    expect(cards.filter((card) => card.includes('You start here'))).toEqual([
      expect.stringMatching(/^Viewer/),
    ])
  })

  it('sends signed-in users to the dashboard', async () => {
    const { router } = renderAt('/register', { as: 'viewer' })

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
  })
})

describe('sign-in page link', () => {
  it('offers registration when it is enabled', async () => {
    renderAt('/login', { as: null })

    expect(await screen.findByRole('link', { name: 'Create an account' })).toHaveAttribute(
      'href',
      '/register',
    )
  })

  it('hides registration when it is disabled', async () => {
    registrationDisabled()
    renderAt('/login', { as: null })

    await screen.findByRole('button', { name: 'Sign in' })
    await waitFor(() => {
      expect(screen.queryByRole('link', { name: 'Create an account' })).not.toBeInTheDocument()
    })
  })
})
