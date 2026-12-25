import { QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter, RouterProvider } from 'react-router'

import { createQueryClient } from './api/queryClient.ts'
import { SessionProvider } from './auth/SessionProvider.tsx'
import { trackNavigationDirection } from './navigation/transitions.ts'
import { routes } from './routes.tsx'
import { ThemeProvider } from './theme/ThemeProvider.tsx'

const router = createBrowserRouter(routes)
trackNavigationDirection(router)
const queryClient = createQueryClient()

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <ThemeProvider>
          <RouterProvider router={router} />
        </ThemeProvider>
      </SessionProvider>
    </QueryClientProvider>
  )
}

export default App
