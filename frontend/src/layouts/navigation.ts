export interface NavItem {
  to: string
  label: string
  /** Match only the exact path (used for the root route). */
  end?: boolean
}

export const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/targets', label: 'Targets' },
  { to: '/scans', label: 'Scans' },
  { to: '/findings', label: 'Findings' },
  { to: '/governance', label: 'Governance' },
  { to: '/rules', label: 'Rules' },
  { to: '/api-keys', label: 'API keys' },
  { to: '/webhooks', label: 'Webhooks' },
  { to: '/settings', label: 'Settings' },
]
