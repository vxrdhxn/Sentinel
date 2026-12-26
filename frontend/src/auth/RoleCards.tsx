import { ROLE_LABELS } from './session-context.ts'

/** From the permission table in backend/app/auth/roles.py. Each role adds to the one before. */
const ROLES = [
  { role: 'admin', can: 'Add targets and webhooks, write rules, and decide who does what' },
  { role: 'analyst', can: 'Start scans, then confirm, assign and close findings' },
  { role: 'viewer', can: 'See every target, scan and finding, and create API keys' },
] as const

/** What each role adds, as a stack of cards. New accounts are the one in front. */
export function RoleCards() {
  return (
    <ul aria-label="What each role can do" className="role-cards">
      {ROLES.map(({ role, can }) => (
        <li key={role} className="role-card" data-first={role === 'viewer'}>
          <p className="flex items-baseline justify-between gap-4">
            <span className="text-title tracking-tight">{ROLE_LABELS[role] ?? role}</span>
            {role === 'viewer' && <span className="chip">You start here</span>}
          </p>
          <p className="mt-2 max-w-sm text-sm text-balance">{can}</p>
        </li>
      ))}
    </ul>
  )
}
