import type { ExampleLine } from './exampleFile.ts'

/**
 * hidden: no scan has read the line. exposed: found. rotated: said to be fixed.
 * verified: read again after the fix, and gone.
 */
export type SecretState = 'hidden' | 'exposed' | 'rotated' | 'verified'

export type Inspection = Readonly<Record<string, SecretState>>

export type InspectionAction =
  /** The lamp moved between two lines. `from` was already under the lamp. */
  { type: 'cross'; from: number; to: number } | { type: 'rotate'; id: string } | { type: 'restart' }

/** What reading a line does to the secret on it. */
const AFTER_READING: Record<SecretState, SecretState> = {
  hidden: 'exposed',
  exposed: 'exposed',
  rotated: 'verified',
  verified: 'verified',
}

export function startInspection(lines: readonly ExampleLine[]): Inspection {
  const secrets = lines.flatMap((line) => (line.secret ? [line.secret] : []))
  return Object.fromEntries(secrets.map((secret) => [secret.id, 'hidden']))
}

function isCrossed(line: number, from: number, to: number): boolean {
  return to > from ? line > from && line <= to : line < from && line >= to
}

export function createInspectionReducer(lines: readonly ExampleLine[]) {
  return function reduce(state: Inspection, action: InspectionAction): Inspection {
    switch (action.type) {
      case 'cross': {
        const next = { ...state }
        lines.forEach(({ secret }, index) => {
          if (!secret || !isCrossed(index, action.from, action.to)) return
          next[secret.id] = AFTER_READING[state[secret.id] ?? 'hidden']
        })
        return next
      }
      case 'rotate':
        return state[action.id] === 'exposed' ? { ...state, [action.id]: 'rotated' } : state
      case 'restart':
        return startInspection(lines)
    }
  }
}

export type Stage = 'searching' | 'found' | 'unproven' | 'remaining' | 'clear'

/** Where the visitor is in the loop: search, fix, prove. */
export function inspectionStage(state: Inspection): Stage {
  const states = Object.values(state)
  if (states.includes('hidden')) return 'searching'
  if (states.every((item) => item === 'verified')) return 'clear'
  if (states.includes('rotated')) return 'unproven'
  return states.includes('verified') ? 'remaining' : 'found'
}

export function countInState(state: Inspection, wanted: SecretState): number {
  return Object.values(state).filter((item) => item === wanted).length
}
