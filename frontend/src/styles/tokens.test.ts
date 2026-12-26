import { describe, expect, it } from 'vitest'

import tokensCss from './tokens.css?raw'

type Tokens = Record<string, string>

function readTokens(selector: string): Tokens {
  const start = tokensCss.indexOf(`${selector} {`)
  const block = tokensCss.slice(start, tokensCss.indexOf('\n}', start))
  return Object.fromEntries(
    [...block.matchAll(/--app-([\w-]+): (#[0-9a-f]{6});/g)].map((match) => [match[1], match[2]]),
  ) as Tokens
}

/** WCAG relative luminance. */
function luminance(hex: string): number {
  const [red = 0, green = 0, blue = 0] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function contrast(first: string, second: string): number {
  const [light = 0, dark = 0] = [luminance(first), luminance(second)].sort((a, b) => b - a)
  return (light + 0.05) / (dark + 0.05)
}

const SURFACES = ['bg', 'surface', 'surface-muted']

/** Text needs 4.5:1 (WCAG 1.4.3). */
const TEXT_PAIRS: [string, string][] = [
  ...['fg', 'muted', 'accent-ink', 'glow-ink', 'verified-ink', 'danger'].flatMap((text) =>
    SURFACES.map((surface): [string, string] => [text, surface]),
  ),
  ['fg', 'accent-soft'],
  ['fg', 'danger-soft'],
  ['accent-fg', 'accent'],
  ['danger-fg', 'danger'],
  ['danger', 'danger-soft'],
  ['glow-fg', 'glow'],
  ['glow-ink', 'glow-soft'],
  ['verified-ink', 'verified-soft'],
]

/** Control outlines and meaningful marks need 3:1 (WCAG 1.4.11). */
const MARK_PAIRS: [string, string][] = [
  ['control', 'bg'],
  ['control', 'surface'],
  ['accent', 'bg'],
  ['accent-ink', 'surface-muted'],
  ['verified', 'surface'],
]

describe.each([
  ['app', "[data-theme='dark']"],
  ['light', "[data-theme='light']"],
  ['purple', "[data-theme='purple']"],
])('%s palette', (_name, selector) => {
  const tokens = readTokens(selector)

  function ratio(first: string, second: string): number {
    return contrast(tokens[first] ?? '', tokens[second] ?? '')
  }

  it.each(TEXT_PAIRS)('%s text on %s is readable', (text, surface) => {
    expect(ratio(text, surface)).toBeGreaterThanOrEqual(4.5)
  })

  it.each(MARK_PAIRS)('%s marks on %s are visible', (mark, surface) => {
    expect(ratio(mark, surface)).toBeGreaterThanOrEqual(3)
  })
})
