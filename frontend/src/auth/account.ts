import type { AccountType, User } from '../api/types.ts'
import { ROLE_LABELS } from './session-context.ts'

/** Same limit as WORKSPACE_NAME_MAX_LENGTH in backend/app/models/workspace.py. */
export const TEAM_NAME_MAX_LENGTH = 100

/** Only the owner of a team invites people, removes them and changes their roles. */
export function managesPeople(user: User | null): boolean {
  return user !== null && user.is_owner && user.workspace.kind === 'team'
}

/**
 * Whether the user may use what belongs to whoever runs the server: its AWS and Kubernetes
 * access, its folders, its plugins and its configuration.
 */
export function mayUseServer(user: User | null): boolean {
  return user !== null && user.role === 'admin' && user.workspace.server_access
}

/** What the user is in their team. Someone with a personal account has no role to speak of. */
export function standing(user: User): string {
  if (user.workspace.kind === 'personal') return 'Personal account'
  return user.is_owner ? 'Owner' : (ROLE_LABELS[user.role] ?? user.role)
}

const LAST_TYPE_KEY = 'sentinel.account-type'

/** The kind of account last used in this browser, so the login page starts on it. */
export function lastAccountType(): AccountType {
  try {
    return window.localStorage.getItem(LAST_TYPE_KEY) === 'team' ? 'team' : 'personal'
  } catch {
    return 'personal' // The browser keeps nothing for this site.
  }
}

/** Remembers the kind only: never who logged in, and never the token. */
export function rememberAccountType(type: AccountType): void {
  try {
    window.localStorage.setItem(LAST_TYPE_KEY, type)
  } catch {
    // Not remembered; the login page starts on Personal.
  }
}
