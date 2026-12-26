import type { IconName } from './NavIcon.tsx'

export interface NavItem {
  to: string
  label: string
  icon: IconName
  /** Match only the exact path (used for the root route). */
  end?: boolean
}

export const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', end: true },
  { to: '/targets', label: 'Targets', icon: 'targets' },
  { to: '/scans', label: 'Scans', icon: 'scans' },
  { to: '/findings', label: 'Findings', icon: 'findings' },
  { to: '/governance', label: 'Governance', icon: 'governance' },
  { to: '/rules', label: 'Rules', icon: 'rules' },
  { to: '/api-keys', label: 'API keys', icon: 'keys' },
  { to: '/webhooks', label: 'Webhooks', icon: 'webhooks' },
  { to: '/settings', label: 'Settings', icon: 'settings' },
]
