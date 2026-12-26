import { QueryClientProvider } from '@tanstack/react-query'
import { useEffect } from 'react'
import { createBrowserRouter, RouterProvider } from 'react-router'

import { createQueryClient } from './api/queryClient.ts'
import { SessionProvider } from './auth/SessionProvider.tsx'
import { finishLoading } from './loading/loadingScreen.ts'
import { trackNavigationDirection } from './navigation/transitions.ts'
import { routes } from './routes.tsx'

const router = createBrowserRouter(routes)
trackNavigationDirection(router)
const queryClient = createQueryClient()

function App() {
  // The first page may still be downloading its own file.
  useEffect(() => {
    if (router.state.initialized) {
      finishLoading()
      return
    }
    return router.subscribe((state) => {
      if (state.initialized) finishLoading()
    })
  }, [])

  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <RouterProvider router={router} />
      </SessionProvider>
    </QueryClientProvider>
  )
}

export default App
