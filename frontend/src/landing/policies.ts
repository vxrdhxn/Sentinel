/** Findings of the made-up team in GovernanceScene, all still open. */
interface OpenFinding {
  severity: 'critical' | 'high'
  owned: boolean
}

const OPEN_FINDINGS: readonly OpenFinding[] = [
  { severity: 'critical', owned: true },
  { severity: 'high', owned: true },
  { severity: 'high', owned: false },
]

export interface Policy {
  name: string
  /** The last day a finding may stay as it is. */
  days: number
  covers: (finding: OpenFinding) => boolean
}

/** Three of the policies Sentinel recommends (backend/app/governance/policies.py). */
export const POLICIES: readonly Policy[] = [
  {
    name: 'Critical findings fixed within 2 days',
    days: 2,
    covers: (finding) => finding.severity === 'critical',
  },
  {
    name: 'Findings owned within 2 days',
    days: 2,
    covers: (finding) => !finding.owned,
  },
  {
    // Like the scorer, a deadline for one severity also holds for everything above it.
    name: 'High findings fixed within 7 days',
    days: 7,
    covers: () => true,
  },
]

/** How many findings break the policy when they have been open for `day` days. */
export function violations(policy: Policy, day: number): number {
  return day > policy.days ? OPEN_FINDINGS.filter(policy.covers).length : 0
}
