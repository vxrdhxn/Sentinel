import type { RouteObject } from 'react-router'

import { RequireAuth } from './auth/RequireAuth.tsx'
import { AppLayout } from './layouts/AppLayout.tsx'
import { ApiKeysPage } from './pages/ApiKeysPage.tsx'
import { DashboardPage } from './pages/DashboardPage.tsx'
import { FindingDetailPage } from './pages/FindingDetailPage.tsx'
import { FindingsPage } from './pages/FindingsPage.tsx'
import { GovernancePage } from './pages/GovernancePage.tsx'
import { LoginPage } from './pages/LoginPage.tsx'
import { NotFoundPage } from './pages/NotFoundPage.tsx'
import { RegisterPage } from './pages/RegisterPage.tsx'
import { FullScreenErrorPage, RouteErrorPage } from './pages/RouteErrorPage.tsx'
import { RulesPage } from './pages/RulesPage.tsx'
import { ScanDetailPage } from './pages/ScanDetailPage.tsx'
import { ScansPage } from './pages/ScansPage.tsx'
import { SettingsPage } from './pages/SettingsPage.tsx'
import { TargetsPage } from './pages/TargetsPage.tsx'
import { WebhooksPage } from './pages/WebhooksPage.tsx'

/** Route tree shared by the browser router (main.tsx) and memory routers in tests. */
export const routes: RouteObject[] = [
  { path: '/register', element: <RegisterPage />, errorElement: <FullScreenErrorPage /> },
  { path: '/login', element: <LoginPage />, errorElement: <FullScreenErrorPage /> },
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
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'targets', element: <TargetsPage /> },
          { path: 'scans', element: <ScansPage /> },
          { path: 'scans/:scanId', element: <ScanDetailPage /> },
          { path: 'findings', element: <FindingsPage /> },
          { path: 'findings/:findingId', element: <FindingDetailPage /> },
          { path: 'governance', element: <GovernancePage /> },
          { path: 'rules', element: <RulesPage /> },
          { path: 'api-keys', element: <ApiKeysPage /> },
          { path: 'webhooks', element: <WebhooksPage /> },
          { path: 'settings', element: <SettingsPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]
