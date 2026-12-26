import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

const HEADLINE = /Finds leaked credentials.*Proves they are gone/

function hero() {
  return within(screen.getByRole('region', { name: 'What Sentinel does' }))
}

/** Reduced motion: the lamp rests on what it found instead of travelling. */
function preferReducedMotion() {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: query.includes('reduced-motion'),
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('arriving signed out', () => {
  it('shows the landing page first', async () => {
    const { router } = renderAt('/', { as: null })
    expect(await screen.findByRole('heading', { level: 1, name: HEADLINE })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/welcome')
  })

  it('leads to the sign-in page and back', async () => {
    const { router, user } = renderAt('/welcome', { as: null })
    await user.click(within(screen.getByRole('banner')).getByRole('link', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Sign in to Sentinel' })).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: 'See how Sentinel works' }))
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/welcome')
    })
  })

  it('offers an account only where people may create one', async () => {
    renderAt('/welcome', { as: null })
    const links = await screen.findAllByRole('link', { name: 'Create an account' })
    links.forEach((link) => {
      expect(link).toHaveAttribute('href', '/register')
    })
  })

  it('hides account creation when the server does not allow it', async () => {
    const asked = vi.fn()
    server.use(
      http.get('*/api/v1/auth/options', () => {
        asked()
        return HttpResponse.json({ self_registration: false })
      }),
    )
    renderAt('/welcome', { as: null })
    await waitFor(() => {
      expect(asked).toHaveBeenCalled()
    })
    expect(screen.queryByRole('link', { name: 'Create an account' })).not.toBeInTheDocument()
  })
})

it('leads people who are signed in to the dashboard', () => {
  renderAt('/welcome', { as: 'viewer' })
  const links = screen.getAllByRole('link', { name: 'Open the dashboard' })
  expect(links).toHaveLength(3)
  expect(links[0]).toHaveAttribute('href', '/')
  expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
})

it('tells the whole story to screen readers, and draws it only for the eyes', () => {
  renderAt('/welcome', { as: null })
  const story = screen.getByRole('region', { name: 'One leaked password, start to finish.' })
  expect(within(story).getAllByRole('listitem')).toHaveLength(7)
  expect(within(story).getByRole('heading', { name: 'The second pass.' })).toBeInTheDocument()
  // The lamp's own copy of the first screen is not read out twice.
  expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
})

describe('the first screen', () => {
  let runFrames: (milliseconds: number) => void

  beforeEach(() => {
    let pending: FrameRequestCallback[] = []
    let time = 0
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) =>
      pending.push(callback),
    )
    vi.stubGlobal('cancelAnimationFrame', () => {
      pending = []
    })
    runFrames = (milliseconds) => {
      const end = time + milliseconds
      act(() => {
        while (time < end) {
          time += 16
          const callbacks = pending
          pending = []
          callbacks.forEach((callback) => {
            callback(time)
          })
        }
      })
    }
  })

  it('finds, rotates and proves, once', async () => {
    const { user } = renderAt('/welcome', { as: null })
    expect(hero().getByText('First pass: reading every line.')).toBeInTheDocument()
    runFrames(2300)
    expect(hero().getByText('Three credentials, in plain sight.')).toBeInTheDocument()
    runFrames(400)
    expect(hero().getByText('Rotated. Not proven yet.')).toBeInTheDocument()
    runFrames(2500)
    expect(hero().getByText('Nothing glows. Proven gone.')).toBeInTheDocument()

    await user.click(hero().getByRole('button', { name: 'Leak them again' }))
    expect(hero().getByText('First pass: reading every line.')).toBeInTheDocument()
    expect(hero().queryByRole('button', { name: 'Leak them again' })).not.toBeInTheDocument()
  })

  it('stands still for people who prefer less motion', () => {
    preferReducedMotion()
    renderAt('/welcome', { as: null })
    expect(hero().getByText('Three credentials, in plain sight.')).toBeInTheDocument()
    runFrames(6000)
    expect(hero().getByText('Three credentials, in plain sight.')).toBeInTheDocument()
  })
})

it('shows when each deadline is missed', () => {
  renderAt('/welcome', { as: null })
  const scene = within(screen.getByRole('region', { name: 'A deadline that notices.' }))
  const day = scene.getByRole('slider', { name: 'Three findings, still open after' })

  fireEvent.change(day, { target: { value: '1' } })
  expect(scene.getAllByText('Met')).toHaveLength(3)
  fireEvent.change(day, { target: { value: '8' } })
  expect(scene.getByText('3 too late')).toBeInTheDocument()
  expect(scene.queryByText('Met')).not.toBeInTheDocument()
})

it('shows an example for every way to connect', async () => {
  const { user } = renderAt('/welcome', { as: null })
  expect(screen.getByLabelText('Pull request example')).toHaveTextContent('sentinel/secrets')
  await user.click(screen.getByRole('radio', { name: 'CI job' }))
  expect(screen.getByLabelText('CI job example')).toHaveTextContent('--fail-on high')
})
