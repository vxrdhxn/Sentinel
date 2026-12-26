import { expect, it } from 'vitest'

import { globeDots, turnTowards } from './dots.ts'

it('puts every dot on the globe, some of them on land', () => {
  const dots = globeDots(500)
  dots.forEach(({ x, y, z }) => {
    expect(Math.hypot(x, y, z)).toBeCloseTo(1)
  })
  const land = dots.filter((dot) => dot.land).length
  expect(land).toBeGreaterThan(100)
  expect(land).toBeLessThan(400)
})

it('turns the short way round', () => {
  expect(turnTowards(0, 1, 0.5)).toBeCloseTo(0.5)
  expect(turnTowards(0.1, Math.PI * 2 - 0.1, 1)).toBeCloseTo(-0.1)
})
