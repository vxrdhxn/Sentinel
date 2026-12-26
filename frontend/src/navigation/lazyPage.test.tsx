import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { RouteErrorPage } from '../pages/RouteErrorPage.tsx'
import { lazyPage } from './lazyPage.ts'

const Page = () => <h1>Rules</h1>

function open(importPage: Parameters<typeof lazyPage>[0]) {
  const router = createMemoryRouter(
    [
      {
        errorElement: <RouteErrorPage />,
        hydrateFallbackElement: <p>Loading</p>,
        children: [{ path: '/', ...lazyPage(importPage).route }],
      },
    ],
    { initialEntries: ['/'] },
  )
  render(<RouterProvider router={router} />)
}

describe('lazyPage', () => {
  it('shows the page once it is downloaded', async () => {
    open(() => Promise.resolve(Page))

    expect(screen.getByText('Loading')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Rules' })).toBeInTheDocument()
  })

  it('downloads once, however often it is asked', async () => {
    const importPage = vi.fn(() => Promise.resolve(Page))
    const page = lazyPage(importPage)

    await Promise.all([page.load(), page.load()])
    await page.load()

    expect(importPage).toHaveBeenCalledTimes(1)
  })

  it('explains a failed download, and downloads again when asked', async () => {
    // React and the router both report the error.
    vi.spyOn(console, 'error').mockReturnValue(undefined)
    const importPage = vi
      .fn(() => Promise.resolve(Page))
      .mockRejectedValueOnce(new TypeError('Failed to fetch /assets/secret-name.js'))
      .mockRejectedValueOnce(new TypeError('Failed to fetch /assets/secret-name.js'))
    open(importPage)

    expect(await screen.findByRole('alert')).toHaveTextContent('This page could not be downloaded.')
    expect(screen.queryByText(/secret-name/)).not.toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    // The button is disabled until the second download has failed too.
    await waitFor(() => {
      expect(importPage).toHaveBeenCalledTimes(2)
      expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled()
    })
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'Rules' })).toBeInTheDocument()
    expect(importPage).toHaveBeenCalledTimes(3)
  })
})
