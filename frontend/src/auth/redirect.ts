import type { AccountType } from '../api/types.ts'

export interface LoginLocationState {
  /** Where to go after signing in. */
  from?: string
  reason?: 'expired' | 'signed_out'
  /** The kind of account chosen on the page the visitor comes from. */
  accountType?: AccountType
}

/** The kind of account in a location's state, which could hold anything. */
export function accountTypeFrom(value: unknown): AccountType | undefined {
  return value === 'personal' || value === 'team' ? value : undefined
}

/** Only allow same-app paths as a post-login destination (prevents open redirects). */
export function safeRedirect(from: unknown): string {
  return typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : '/'
}
