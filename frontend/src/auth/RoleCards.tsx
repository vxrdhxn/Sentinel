import { ROLE_LABELS } from './session-context.ts'

/** From the permission table in backend/app/auth/roles.py. Each role adds to the one before. */
const ROLES = [
  { role: 'viewer', can: 'See the team’s targets, scans and findings, and create API keys' },
  { role: 'analyst', can: 'Start scans, then confirm, assign and close findings' },
  {
    role: 'admin',
    can: 'Add targets and webhooks, and write rules. As the owner, you also invite people and choose their roles',
  },
] as const

/** What each role adds, as a stack of cards. Whoever starts a team has the one in front. */
export function RoleCards() {
  return (
    <ul aria-label="What each role can do" className="role-cards">
      {ROLES.map(({ role, can }) => (
        <li key={role} className="role-card" data-first={role === 'admin'}>
          <p className="flex items-baseline justify-between gap-4">
            <span className="text-title tracking-tight">{ROLE_LABELS[role] ?? role}</span>
            {role === 'admin' && <span className="chip">You start here</span>}
          </p>
          <p className="mt-2 max-w-sm text-sm text-balance">{can}</p>
        </li>
      ))}
    </ul>
  )
}
