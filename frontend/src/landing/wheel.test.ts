import { expect, it } from 'vitest'

import { stepsTo } from './wheel.ts'

it.each([
  [0, 1, 1],
  [0, 3, -1],
  [3, 0, 1],
  [0, 2, 2],
  [2, 2, 0],
])('goes from card %i to card %i in %i steps', (from, to, steps) => {
  expect(stepsTo(from, to, 4)).toBe(steps)
})
