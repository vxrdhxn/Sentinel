import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'

import { server } from '../mocks/server.ts'
import { renderAt } from '../test/render.tsx'

const HEADLINE = /Finds leaked credentials.*Proves they are gone/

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
  expect(links.length).toBeGreaterThan(1)
  links.forEach((link) => {
    expect(link).toHaveAttribute('href', '/')
  })
  expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
})

it('explains how it works in four steps', () => {
  renderAt('/welcome', { as: null })
  const steps = screen.getByRole('region', { name: 'Built to follow a secret from leak to proof' })
  expect(
    within(steps)
      .getAllByRole('heading', { level: 3 })
      .map((step) => step.textContent),
  ).toEqual([
    'Finds it wherever it hides',
    'Says which one to fix first',
    'Proves that the fix worked',
    'Keeps none of your secrets',
  ])
})

it('has a chapter for every link in its header', () => {
  renderAt('/welcome', { as: null })
  const chapters = within(screen.getByRole('navigation', { name: 'Chapters' }))
  chapters.getAllByRole('link').forEach((link) => {
    expect(document.querySelector(link.getAttribute('href') ?? '')).toBeInTheDocument()
  })
})

it('tells each fact once, and lets people pause the strip', async () => {
  const { user } = renderAt('/welcome', { as: null })
  const strip = within(screen.getByRole('region', { name: 'Sentinel in numbers' }))
  // The copy that closes the loop is only for the eyes.
  expect(strip.getAllByRole('listitem')).toHaveLength(6)
  await user.click(strip.getByRole('button', { name: 'Pause' }))
  expect(strip.getByRole('button', { name: 'Play' })).toBeInTheDocument()
})

it('goes round the sources in both directions', async () => {
  const { user } = renderAt('/welcome', { as: null })
  const sources = within(
    screen.getByRole('region', { name: 'One view of every place secrets end up' }),
  )
  expect(sources.getByRole('heading', { name: 'Git' })).toBeInTheDocument()
  await user.click(sources.getByRole('button', { name: 'Next source' }))
  expect(sources.getByRole('heading', { name: 'Kubernetes' })).toBeInTheDocument()
  await user.click(sources.getByRole('button', { name: 'Previous source' }))
  await user.click(sources.getByRole('button', { name: 'Previous source' }))
  expect(sources.getByRole('heading', { name: 'AWS' })).toBeInTheDocument()
})

it('shows when each deadline is missed', () => {
  renderAt('/welcome', { as: null })
  const scene = within(screen.getByRole('region', { name: 'A deadline that notices' }))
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
