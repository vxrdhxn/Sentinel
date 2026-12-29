import type { Role } from '../api/types.ts'
import { ROLE_LABELS } from '../auth/session-context.ts'

/** From the permission table in backend/app/auth/roles.py, least first. */
export const ROLES = ['viewer', 'analyst', 'admin'] as const satisfies readonly Role[]

export const ROLE_HINTS: Record<Role, string> = {
  viewer: 'Can see everything in the team, and change nothing.',
  analyst: 'Can also start scans, and confirm, assign and close findings.',
  admin: 'Can also manage targets, rules, policies and webhooks, but not people.',
}

/** The choices of a role menu. */
export const ROLE_OPTIONS = ROLES.map((role) => ({ value: role, label: ROLE_LABELS[role] ?? role }))
