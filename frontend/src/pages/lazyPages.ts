import { lazyPage } from '../navigation/lazyPage.ts'

/**
 * Pages downloaded when they are needed. The landing page is not one of them: the session is
 * kept in memory only, so most visits start there.
 */
export const lazyPages = {
  login: lazyPage(async () => (await import('./LoginPage.tsx')).LoginPage),
  register: lazyPage(async () => (await import('./RegisterPage.tsx')).RegisterPage),
  join: lazyPage(async () => (await import('./JoinPage.tsx')).JoinPage),
  dashboard: lazyPage(async () => (await import('./DashboardPage.tsx')).DashboardPage),
  targets: lazyPage(async () => (await import('./TargetsPage.tsx')).TargetsPage),
  scans: lazyPage(async () => (await import('./ScansPage.tsx')).ScansPage),
  scanDetail: lazyPage(async () => (await import('./ScanDetailPage.tsx')).ScanDetailPage),
  findings: lazyPage(async () => (await import('./FindingsPage.tsx')).FindingsPage),
  findingDetail: lazyPage(async () => (await import('./FindingDetailPage.tsx')).FindingDetailPage),
  governance: lazyPage(async () => (await import('./GovernancePage.tsx')).GovernancePage),
  rules: lazyPage(async () => (await import('./RulesPage.tsx')).RulesPage),
  apiKeys: lazyPage(async () => (await import('./ApiKeysPage.tsx')).ApiKeysPage),
  webhooks: lazyPage(async () => (await import('./WebhooksPage.tsx')).WebhooksPage),
  team: lazyPage(async () => (await import('./TeamPage.tsx')).TeamPage),
  settings: lazyPage(async () => (await import('./SettingsPage.tsx')).SettingsPage),
  notFound: lazyPage(async () => (await import('./NotFoundPage.tsx')).NotFoundPage),
}

/** Downloads every page ahead of time. One that fails is tried again when it is opened. */
export async function warmPages(): Promise<void> {
  await Promise.allSettled(Object.values(lazyPages).map((page) => page.load()))
}
