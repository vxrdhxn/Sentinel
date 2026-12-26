import type { DetectionRule } from '../api/types.ts'

const MAX_ENTROPY = 8

export function splitKeywords(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}

/** Blank means no minimum. */
export function parseEntropy(value: string): number | null {
  return value.trim() === '' ? null : Number(value)
}

export function entropyError(value: string): string | undefined {
  const entropy = parseEntropy(value)
  if (entropy === null || (entropy >= 0 && entropy <= MAX_ENTROPY)) return undefined
  return `Enter a number from 0 to ${String(MAX_ENTROPY)}.`
}

/** What else a match needs besides the pattern, in words. */
export function ruleLimits(rule: Pick<DetectionRule, 'keywords' | 'entropy'>): string {
  const limits: string[] = []
  const keywords = rule.keywords ?? []
  if (keywords.length > 0) limits.push(`in text with ${keywords.join(' or ')}`)
  if (rule.entropy != null) limits.push(`entropy ${String(rule.entropy)} or more`)
  return limits.length === 0 ? 'Any match counts' : `Only ${limits.join(', ')}`
}
