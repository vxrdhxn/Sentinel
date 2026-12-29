import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, renderHook } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'

import { clearAccessToken, setAccessToken } from '../api/auth.ts'
import { createQueryClient } from '../api/queryClient.ts'
import { SessionProvider } from '../auth/SessionProvider.tsx'
import { MOCK_ACCOUNTS, MOCK_TOKENS, type AccountName } from '../mocks/auth.ts'
import { warmPages } from '../pages/lazyPages.ts'
import { routes as appRoutes } from '../routes.tsx'

/** The same routes with their pages already downloaded, so they render at once. */
function ready(routes: RouteObject[]): RouteObject[] {
  return routes.map((route) => {
    const copy = { ...route }
    delete copy.lazy
    if (copy.children !== undefined) copy.children = ready(copy.children)
    return copy
  })
}

await warmPages()
const routes = ready(appRoutes)

/** A fresh query client per test, with retries off so error states appear immediately. */
export function createTestQueryClient(): QueryClient {
  const client = createQueryClient()
  client.setDefaultOptions({
    queries: { ...client.getDefaultOptions().queries, retry: false, staleTime: 0 },
    mutations: { retry: false },
  })
  return client
}

interface RenderOptions {
  /** Sign in as this mock account (default `admin`, a team's owner), or `null` for nobody. */
  as?: AccountName | null
  /** Start with the account's token but no user, so the app restores the session via /auth/me. */
  restore?: boolean
  /** Router location state, e.g. for the login page. */
  state?: unknown
}

/** Renders the full app route tree at the given path using an in-memory router. */
export function renderAt(
  path: string,
  { as = 'admin', restore = false, state }: RenderOptions = {},
) {
  if (as === null) clearAccessToken()
  else setAccessToken(MOCK_TOKENS[as])

  const url = new URL(path, 'http://localhost')
  const router = createMemoryRouter(routes, {
    initialEntries: [{ pathname: url.pathname, search: url.search, hash: url.hash, state }],
  })
  const queryClient = createTestQueryClient()
  const user = userEvent.setup()
  const initialUser = as === null || restore ? null : MOCK_ACCOUNTS[as].user
  const result = render(
    <QueryClientProvider client={queryClient}>
      <SessionProvider initialUser={initialUser}>
        <RouterProvider router={router} />
      </SessionProvider>
    </QueryClientProvider>,
  )
  return { ...result, router, queryClient, user }
}

/** Renders a hook inside a QueryClientProvider. */
export function renderQueryHook<T>(hook: () => T) {
  const queryClient = createTestQueryClient()
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
  return { ...renderHook(hook, { wrapper }), queryClient }
}
