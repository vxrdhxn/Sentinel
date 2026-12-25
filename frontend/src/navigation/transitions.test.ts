import { createBrowserRouter } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'

import { trackNavigationDirection } from './transitions.ts'

afterEach(() => {
  delete document.documentElement.dataset.navigation
  window.history.replaceState(null, '', '/')
})

it('records whether the last navigation went back or forward', async () => {
  const router = createBrowserRouter([{ path: '*', element: null }])
  const stop = trackNavigationDirection(router)
  const direction = () => document.documentElement.dataset.navigation

  await router.navigate('/findings')
  expect(direction()).toBe('forward')

  void router.navigate(-1)
  await vi.waitFor(() => {
    expect(direction()).toBe('back')
  })

  void router.navigate(1)
  await vi.waitFor(() => {
    expect(direction()).toBe('forward')
  })

  stop()
  router.dispose()
})
