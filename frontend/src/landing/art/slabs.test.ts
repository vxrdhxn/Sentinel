import { expect, it } from 'vitest'

import { fanFaces, type FanShape } from './slabs.ts'

const SHAPE: FanShape = {
  count: 12,
  length: 0.6,
  thickness: 0.1,
  height: 0.3,
  lean: 0.4,
  tilt: 0.8,
}

it('shows some faces of every slab, and never all six', () => {
  const faces = fanFaces(SHAPE, 0)
  for (let slab = 0; slab < SHAPE.count; slab += 1) {
    const visible = faces.filter((face) => face.around === slab / SHAPE.count)
    expect(visible.length).toBeGreaterThan(0)
    expect(visible.length).toBeLessThanOrEqual(3)
  }
})

it('looks the same after turning by one slab', () => {
  const corners = (turn: number) =>
    fanFaces(SHAPE, turn)
      .map((face) => face.points.flat().map((value) => (value + 0).toFixed(3)))
      .map((values) => values.join().replaceAll('-0.000', '0.000'))
      .sort()
  // Not from 0, where one face is seen exactly edge on.
  expect(corners(0.1 + (Math.PI * 2) / SHAPE.count)).toEqual(corners(0.1))
})
