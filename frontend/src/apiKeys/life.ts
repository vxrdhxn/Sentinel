import type { ApiKey } from '../api/types.ts'

const DAY = 86_400_000

/** A key this close to its end is pointed out, while there is time to replace it. */
const SOON_DAYS = 14

export type KeyLifeState = 'unlimited' | 'active' | 'soon' | 'expired'

export interface KeyLife {
  state: KeyLifeState
  /** How much of its time is left, from 1 when created to 0 when expired. */
  share: number
  label: string
}

export function keyLife(
  key: Pick<ApiKey, 'created_at' | 'expires_at'>,
  now: number = Date.now(),
): KeyLife {
  if (key.expires_at === null) return { state: 'unlimited', share: 1, label: 'Does not expire' }

  const end = Date.parse(key.expires_at)
  const left = end - now
  if (left <= 0) return { state: 'expired', share: 0, label: 'Expired' }

  const total = end - Date.parse(key.created_at)
  return {
    state: left < SOON_DAYS * DAY ? 'soon' : 'active',
    share: total > 0 ? Math.min(left / total, 1) : 0,
    label: timeLeft(left),
  }
}

function timeLeft(left: number): string {
  if (left < DAY) return 'Less than a day left'
  // Rounded, so a key made a moment ago for 30 days does not say 29.
  const days = Math.round(left / DAY)
  return days === 1 ? '1 day left' : `${String(days)} days left`
}

/** When a key made now with this many days would stop working. */
export function expiryDate(days: number, now: number = Date.now()): string {
  return new Date(now + days * DAY).toISOString()
}
