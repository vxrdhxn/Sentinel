import { createContext, useContext } from 'react'

import type { AccountType, User } from '../api/types.ts'

export type SessionStatus = 'loading' | 'authenticated' | 'anonymous'

/** Why the user is signed out, so the login page can explain it. */
export type SignOutReason = 'expired' | 'signed_out'

export interface SessionValue {
  status: SessionStatus
  user: User | null
  reason: SignOutReason | null
  /**
   * Sign in; rejects with an ApiError: `unauthorized` for a wrong password, `conflict` when the
   * account is of the other type.
   */
  signIn: (email: string, password: string, accountType: AccountType) => Promise<User>
  signOut: () => void
  /** Swap in a newly issued token (after a password change, which revokes the old one). */
  replaceToken: (accessToken: string, expiresIn: number) => void
}

export const SessionContext = createContext<SessionValue | null>(null)

export function useSession(): SessionValue {
  const value = useContext(SessionContext)
  if (value === null) {
    throw new Error('useSession must be used within a SessionProvider')
  }
  return value
}

export const ROLE_LABELS: Record<string, string> = {
  admin: 'Admin',
  analyst: 'Analyst',
  viewer: 'Viewer',
}
