import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { getAccessToken } from '../api/auth.ts'
import { MOCK_ACCOUNTS } from '../mocks/auth.ts'
import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

type User = ReturnType<typeof renderAt>['user']

function chooseTeam(user: User) {
  return user.click(screen.getByRole('radio', { name: /^Team/ }))
}

async function fillIn(user: User, email: string, password: string, confirm = password) {
  await user.type(await screen.findByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Password'), password)
  await user.type(screen.getByLabelText('Confirm password'), confirm)
  await user.click(screen.getByRole('button', { name: 'Sign up' }))
}

function registrationDisabled() {
  server.use(
    http.get('*/api/v1/auth/options', () => HttpResponse.json({ self_registration: false })),
  )
}

describe('register page', () => {
  it('creates a personal account and signs it in', async () => {
    const { router, user } = renderAt('/register', { as: null })

    await fillIn(user, '  New.User@Example.com ', 'correct-horse-battery')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(await screen.findByText('new.user@example.com')).toBeInTheDocument()
    expect(screen.getByText('Personal account')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Team' })).not.toBeInTheDocument()
    expect(getAccessToken()).not.toBeNull()
  })

  it('creates a team and makes whoever signs up its owner', async () => {
    const { router, user } = renderAt('/register', { as: null })
    await screen.findByLabelText('Email')

    await chooseTeam(user)
    await user.type(screen.getByLabelText('Team name'), '  Payments ')
    await fillIn(user, 'lead@example.com', 'correct-horse-battery')

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
    expect(await screen.findByText('Payments')).toBeInTheDocument()
    expect(screen.getByText('Owner')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Team' })).toBeInTheDocument()
  })

  it('asks for a team name only when there is a team', async () => {
    const { router, user } = renderAt('/register', { as: null })
    await screen.findByLabelText('Email')
    expect(screen.queryByLabelText('Team name')).not.toBeInTheDocument()

    await chooseTeam(user)
    await fillIn(user, 'lead@example.com', 'correct-horse-battery')

    expect(screen.getByText('Enter a name for your team.')).toBeInTheDocument()
    expect(screen.getByText(/Joining a team that already exists/)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/register')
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

    expect(await screen.findByText(/This server is not open for sign-ups/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sign up' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login')
  })

  it('offers a retry when the options cannot be loaded', async () => {
    server.use(http.get('*/api/v1/auth/options', () => HttpResponse.error(), { once: true }))
    const { user } = renderAt('/register', { as: null })

    await user.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('button', { name: 'Sign up' })).toBeInTheDocument()
  })

  it('says what each role in a team can do, and which one is the first', async () => {
    const { user } = renderAt('/register', { as: null })
    await screen.findByLabelText('Email')
    expect(screen.queryByRole('list', { name: 'What each role can do' })).not.toBeInTheDocument()
    await chooseTeam(user)
    const roles = within(screen.getByRole('list', { name: 'What each role can do' }))

    const cards = roles.getAllByRole('listitem').map((card) => card.textContent)
    expect(cards).toHaveLength(3)
    expect(cards.filter((card) => card.includes('You start here'))).toEqual([
      expect.stringMatching(/^Admin/),
    ])
  })

  it('sends signed-in users to the dashboard', async () => {
    const { router } = renderAt('/register', { as: 'viewer' })

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/')
    })
  })
})

it('is one link away from the login page', async () => {
  const { user } = renderAt('/login', { as: null })

  await user.click(await screen.findByRole('link', { name: 'Sign up' }))
  expect(await screen.findByRole('heading', { name: 'Sign up for Sentinel' })).toBeInTheDocument()

  await user.click(screen.getByRole('link', { name: 'Log in' }))
  expect(await screen.findByRole('heading', { name: 'Log in to Sentinel' })).toBeInTheDocument()
})

it('keeps the kind of account between signing up and logging in', async () => {
  const { user } = renderAt('/register', { as: null })
  await screen.findByLabelText('Email')
  await chooseTeam(user)

  await user.click(screen.getByRole('link', { name: 'Log in' }))

  await screen.findByRole('heading', { name: 'Log in to Sentinel' })
  expect(screen.getByRole('radio', { name: /^Team/ })).toBeChecked()
})
