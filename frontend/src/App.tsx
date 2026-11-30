import { createBrowserRouter, RouterProvider } from 'react-router'

import { routes } from './routes.tsx'
import { ThemeProvider } from './theme/ThemeProvider.tsx'

const router = createBrowserRouter(routes)

function App() {
  return (
    <ThemeProvider>
      <RouterProvider router={router} />
    </ThemeProvider>
  )
}

export default App
