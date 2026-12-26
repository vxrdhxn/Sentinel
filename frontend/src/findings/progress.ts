import type { Finding, FindingEvent } from '../api/types.ts'

export type StepState = 'done' | 'current' | 'skipped' | 'ahead'

export interface ProgressStep {
  label: string
  state: StepState
  /** When the finding got here, where that is known. */
  at: string | null
}

export interface FindingProgress {
  steps: ProgressStep[]
  /** Where it stands, in a few words. */
  headline: string
  /** What to do next, or why there is nothing to do. */
  next: string
  /** Only a new scan can move it on. */
  needsRescan: boolean
}

type ProgressFields = Pick<
  Finding,
  'status' | 'verification_status' | 'verification_updated_at' | 'created_at'
>

function describe({ status, verification_status: verification }: ProgressFields) {
  if (status === 'false_positive') {
    return {
      headline: 'Not a real credential.',
      next: 'Marked as a false positive. If that was a mistake, confirm it and it opens again.',
    }
  }
  if (status === 'remediated') {
    return verification === 'verified'
      ? {
          headline: 'Proven gone.',
          next: 'A rescan did not find it in the current code. Later scans keep checking.',
        }
      : {
          headline: 'Fixed, but not proven.',
          next: 'Rescan the target. If the credential is gone, the scan proves this fix.',
        }
  }
  if (verification === 'regressed') {
    return {
      headline: 'It came back.',
      next: 'A scan found it again after it was remediated. Rotate it, and find out how it returned.',
    }
  }
  if (verification === 'not_detected') {
    return {
      headline: 'Missing from the last scan.',
      next: 'If someone fixed it, mark it remediated. The next scan then checks the fix.',
    }
  }
  return status === 'confirmed'
    ? {
        headline: 'Real, and still exposed.',
        next: 'Rotate the credential and remove it from the code, then mark it remediated.',
      }
    : {
        headline: 'Exposed, not reviewed yet.',
        next: 'Decide whether it is real: confirm it, or mark it as a false positive.',
      }
}

/** When the finding last moved to a status. Events are newest first. */
function reached(status: Finding['status'], events: readonly FindingEvent[]): string | null {
  return events.find((event) => event.to_status === status)?.created_at ?? null
}

/** The finding's way from found to proven gone. `events` is undefined until they load. */
export function progressOf(
  finding: ProgressFields,
  events: readonly FindingEvent[] | undefined,
): FindingProgress {
  const history = events ?? []
  const found: ProgressStep = { label: 'Found', state: 'done', at: finding.created_at }

  if (finding.status === 'false_positive') {
    const closed: ProgressStep = {
      label: 'False positive',
      state: 'current',
      at: reached('false_positive', history),
    }
    return { steps: [found, closed], ...describe(finding), needsRescan: false }
  }

  const proven = finding.status === 'remediated' && finding.verification_status === 'verified'
  const position = proven ? 3 : { discovered: 0, confirmed: 1, remediated: 2 }[finding.status]
  const stateAt = (index: number): StepState =>
    index === position ? 'current' : index < position ? 'done' : 'ahead'

  const confirmedAt = reached('confirmed', history)
  const wasSkipped = position > 1 && events !== undefined && confirmedAt === null
  const steps: ProgressStep[] = [
    { ...found, state: stateAt(0) },
    { label: 'Confirmed', state: wasSkipped ? 'skipped' : stateAt(1), at: confirmedAt },
    { label: 'Remediated', state: stateAt(2), at: reached('remediated', history) },
    { label: 'Proven gone', state: stateAt(3), at: finding.verification_updated_at },
  ]
  return {
    // A finding that came back has old dates for steps it has yet to reach again.
    steps: steps.map((step) => (step.state === 'ahead' ? { ...step, at: null } : step)),
    ...describe(finding),
    needsRescan: finding.status === 'remediated' && !proven,
  }
}
