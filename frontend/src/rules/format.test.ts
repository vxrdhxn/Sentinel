import { describe, expect, it } from 'vitest'

import { entropyError, parseEntropy, ruleLimits, splitKeywords } from './format.ts'

describe('rule form values', () => {
  it('splits keywords and drops blanks', () => {
    expect(splitKeywords(' a, ,b ')).toEqual(['a', 'b'])
  })

  it('treats blank entropy as no minimum', () => {
    expect(parseEntropy(' ')).toBeNull()
    expect(parseEntropy('3.5')).toBe(3.5)
  })

  it('accepts entropy from 0 to 8 only', () => {
    for (const good of ['', '0', '3.5', '8']) expect(entropyError(good)).toBeUndefined()
    for (const bad of ['abc', '-1', '8.1', '3,5']) expect(entropyError(bad)).toMatch(/0 to 8/)
  })
})

describe('ruleLimits', () => {
  it('says what else a match needs', () => {
    expect(ruleLimits({ keywords: [], entropy: null })).toBe('Any match counts')
    expect(ruleLimits({ keywords: ['a_', 'b_'], entropy: 3.5 })).toBe(
      'Only in text with a_ or b_, entropy 3.5 or more',
    )
  })
})
