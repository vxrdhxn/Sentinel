import type { RouteObject } from 'react-router'

import { RequireAuth } from './auth/RequireAuth.tsx'
import { AppLayout } from './layouts/AppLayout.tsx'
import { LandingPage } from './pages/LandingPage.tsx'
import { lazyPages } from './pages/lazyPages.ts'
import { FullScreenErrorPage, RouteErrorPage } from './pages/RouteErrorPage.tsx'

/** Route tree shared by the browser router (main.tsx) and memory routers in tests. */
export const routes: RouteObject[] = [
  {
    path: '/register',
    ...lazyPages.register.route,
    hydrateFallbackElement: <></>,
    errorElement: <FullScreenErrorPage />,
  },
  {
    path: '/login',
    ...lazyPages.login.route,
    hydrateFallbackElement: <></>,
    errorElement: <FullScreenErrorPage />,
  },
  {
    path: '/join',
    ...lazyPages.join.route,
    hydrateFallbackElement: <></>,
    errorElement: <FullScreenErrorPage />,
  },
  { path: '/welcome', element: <LandingPage />, errorElement: <FullScreenErrorPage /> },
  {
    path: '/',
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    errorElement: <FullScreenErrorPage />,
    children: [
      {
        // A page that breaks leaves the navigation around it working.
        errorElement: <RouteErrorPage />,
        // Only the page waits for its file, so signed-out visitors are sent on at once.
        hydrateFallbackElement: <></>,
        children: [
          { index: true, ...lazyPages.dashboard.route },
          { path: 'targets', ...lazyPages.targets.route },
          { path: 'scans', ...lazyPages.scans.route },
          { path: 'scans/:scanId', ...lazyPages.scanDetail.route },
          { path: 'findings', ...lazyPages.findings.route },
          { path: 'findings/:findingId', ...lazyPages.findingDetail.route },
          { path: 'governance', ...lazyPages.governance.route },
          { path: 'rules', ...lazyPages.rules.route },
          { path: 'api-keys', ...lazyPages.apiKeys.route },
          { path: 'webhooks', ...lazyPages.webhooks.route },
          { path: 'team', ...lazyPages.team.route },
          { path: 'settings', ...lazyPages.settings.route },
          { path: '*', ...lazyPages.notFound.route },
        ],
      },
    ],
  },
]
