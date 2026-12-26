import type { ExposureLevel, SecretType, Severity } from '../api/types.ts'

/**
 * The points Sentinel's risk scorer gives (backend/app/risk/rules.py), for the interactive
 * example on the landing page. Real findings always show the score the API returns.
 */
export const TYPE_POINTS = {
  cloud_credential: 30,
  database_credential: 28,
  api_key: 25,
  auth_token: 20,
  generic_credential: 15,
} as const satisfies Partial<Record<SecretType, number>>

export type ScoredType = keyof typeof TYPE_POINTS

export const EXPOSURE_POINTS: Record<ExposureLevel, number> = { local: 0, internal: 12, public: 25 }

export const CERTAIN_POINTS = 20
export const HIGH_IMPACT_POINTS = 15

const SEVERITY_THRESHOLDS: readonly [number, Severity][] = [
  [75, 'critical'],
  [50, 'high'],
  [25, 'medium'],
  [0, 'low'],
]

export function severityOf(score: number): Severity {
  return SEVERITY_THRESHOLDS.find(([minimum]) => score >= minimum)?.[1] ?? 'low'
}
