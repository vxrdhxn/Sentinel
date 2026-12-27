import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderAt } from '../test/render.tsx'

const HEADLINE = /Finds leaks.*Proves fixes/

describe('arriving signed out', () => {
  it('shows the landing page first', async () => {
    const { router } = renderAt('/', { as: null })
    expect(await screen.findByRole('heading', { level: 1, name: HEADLINE })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/welcome')
  })

  it('leads to the login page and back', async () => {
    const { router, user } = renderAt('/welcome', { as: null })
    await user.click(within(screen.getByRole('contentinfo')).getByRole('link', { name: 'Log in' }))
    expect(await screen.findByRole('heading', { name: 'Log in to Sentinel' })).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: 'See how Sentinel works' }))
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/welcome')
    })
  })

  it.each([
    ['Log in', 'Log in to Sentinel'],
    ['Sign up', 'Sign up for Sentinel'],
  ])('has %s in the bar, which leads to a page of its own', async (link, heading) => {
    const { user } = renderAt('/welcome', { as: null })
    // The closed menu has the same links.
    const bar = document.querySelector<HTMLElement>('.landing-bar')
    if (bar === null) throw new Error('The bar is missing')
    await user.click(within(bar).getByRole('link', { name: link }))
    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
  })
})

it('leads people who are signed in to the dashboard', () => {
  renderAt('/welcome', { as: 'viewer' })
  const links = screen.getAllByRole('link', { name: 'Open the dashboard' })
  expect(links.length).toBeGreaterThan(1)
  links.forEach((link) => {
    expect(link).toHaveAttribute('href', '/')
  })
  expect(screen.queryByRole('link', { name: 'Log in' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Sign up' })).not.toBeInTheDocument()
})

it('explains how it works in four steps, one card at a time', async () => {
  const { user } = renderAt('/welcome', { as: null })
  const steps = within(screen.getByRole('region', { name: 'Follows a secret from leak to proof' }))
  // The cards beside the one being read are only for the eyes.
  const reading = () => steps.getByRole('heading', { level: 3 }).textContent
  expect(reading()).toBe('Finds it wherever it hides')
  for (const [tab, title] of [
    ['Protect', 'Never shows your secrets'],
    ['Find', 'Finds it wherever it hides'],
    ['Rank', 'Says which one to fix first'],
    ['Prove', 'Proves that the fix worked'],
  ] as const) {
    await user.click(steps.getByRole('radio', { name: tab }))
    expect(reading()).toBe(title)
  }
})

it('opens a menu with a link to every chapter, and closes it again', async () => {
  const { user } = renderAt('/welcome', { as: null })
  const menu = screen.getByRole('button', { name: 'Menu' })
  expect(menu).toHaveAttribute('aria-expanded', 'false')
  await user.click(menu)
  expect(menu).toHaveAttribute('aria-expanded', 'true')

  const chapters = within(screen.getByRole('navigation', { name: 'Chapters' }))
  chapters.getAllByRole('link').forEach((link) => {
    expect(document.querySelector(link.getAttribute('href') ?? '')).toBeInTheDocument()
  })

  await user.keyboard('{Escape}')
  expect(menu).toHaveAttribute('aria-expanded', 'false')
  await user.click(menu)
  await user.click(chapters.getByRole('link', { name: 'Sources' }))
  expect(menu).toHaveAttribute('aria-expanded', 'false')
})

it('lets people stop everything that moves by itself', async () => {
  const { user } = renderAt('/welcome', { as: null })
  await user.click(screen.getByRole('button', { name: 'Pause motion' }))
  expect(document.querySelector('.landing')).toHaveAttribute('data-paused', 'true')
  await user.click(screen.getByRole('button', { name: 'Play motion' }))
  expect(document.querySelector('.landing')).toHaveAttribute('data-paused', 'false')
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
