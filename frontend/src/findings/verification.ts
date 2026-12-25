import type { Finding } from '../api/types.ts'

/**
 * Where a finding stands: exposed (still a live problem), proven (fixed, and a rescan found it
 * gone) or quiet (closed, or missing from the last scan, but nothing is proven).
 */
export type FindingStanding = 'exposed' | 'proven' | 'quiet'

type StandingFields = Pick<Finding, 'status' | 'verification_status'>

export function standingOf(finding: StandingFields): FindingStanding {
  if (finding.status === 'remediated') {
    return finding.verification_status === 'verified' ? 'proven' : 'quiet'
  }
  if (finding.status === 'false_positive' || finding.verification_status === 'not_detected') {
    return 'quiet'
  }
  return 'exposed'
}

/** What rescans add to the status, or null when they have nothing to add. */
export function verificationNote(finding: StandingFields): string | null {
  switch (finding.verification_status) {
    case 'verified':
      return 'Proven gone'
    case 'regressed':
      return 'Came back'
    case 'not_detected':
      return 'Not in the last scan'
    case null:
      return finding.status === 'remediated' ? 'Not proven yet' : null
  }
}
