import { expect, it } from 'vitest'

import { DURATION } from '../motion/tokens.ts'
import { lampAt } from './usePasses.ts'

it('reads the page down, rests, and reads it again on the way up', () => {
  const { pass, rest } = DURATION
  expect(lampAt(0)).toBe(0)
  expect(lampAt(pass / 2)).toBeCloseTo(0.5)
  expect(lampAt(pass)).toBe(1)
  expect(lampAt(pass + rest / 2)).toBe(1)
  expect(lampAt(pass + rest + pass / 2)).toBeCloseTo(0.5)
  expect(lampAt(pass + rest + pass)).toBeCloseTo(0)
})

it('ends within five seconds, so nothing on the page moves on its own for long', () => {
  expect(2 * DURATION.pass + DURATION.rest).toBeLessThan(5000)
})
