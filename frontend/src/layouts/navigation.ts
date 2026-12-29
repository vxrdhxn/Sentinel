import type { User } from '../api/types.ts'
import { managesPeople } from '../auth/account.ts'
import type { IconName } from './NavIcon.tsx'

export interface NavItem {
  to: string
  label: string
  icon: IconName
  /** Match only the exact path (used for the root route). */
  end?: boolean
  /** Who the page is for, when it is not for everyone. */
  for?: (user: User | null) => boolean
}

const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', end: true },
  { to: '/targets', label: 'Targets', icon: 'targets' },
  { to: '/scans', label: 'Scans', icon: 'scans' },
  { to: '/findings', label: 'Findings', icon: 'findings' },
  { to: '/governance', label: 'Governance', icon: 'governance' },
  { to: '/rules', label: 'Rules', icon: 'rules' },
  { to: '/api-keys', label: 'API keys', icon: 'keys' },
  { to: '/webhooks', label: 'Webhooks', icon: 'webhooks' },
  { to: '/team', label: 'Team', icon: 'team', for: managesPeople },
  { to: '/settings', label: 'Settings', icon: 'settings' },
]

/** The pages in the rail for this user. */
export function navItemsFor(user: User | null): readonly NavItem[] {
  return NAV_ITEMS.filter((item) => item.for?.(user) ?? true)
}
