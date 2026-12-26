/** Points spread evenly over a globe, with made-up land. Drawn by DotGlobe. */

export interface Dot {
  /** On a globe with a radius of 1: right, up, towards the viewer. */
  x: number
  y: number
  z: number
  land: boolean
}

const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5))

/** Smooth, irregular shapes: no real coastline. */
function isLand(x: number, y: number, z: number): boolean {
  const large =
    Math.sin(3.1 * x + 1.7 * y) + Math.sin(2.7 * y - 2.2 * z + 1) + Math.sin(3.4 * z + 2)
  const small = Math.sin(9 * x - 4 * z) * Math.sin(8 * y + 3 * x)
  return large + small * 0.6 > 0.35
}

export function globeDots(count: number): Dot[] {
  return Array.from({ length: count }, (_, index) => {
    const y = 1 - ((index + 0.5) / count) * 2
    const ring = Math.sqrt(1 - y * y)
    const x = Math.cos(GOLDEN_ANGLE * index) * ring
    const z = Math.sin(GOLDEN_ANGLE * index) * ring
    return { x, y, z, land: isLand(x, y, z) }
  })
}

/** A share of the way from one angle to another, going the short way round. */
export function turnTowards(from: number, to: number, share: number): number {
  const full = Math.PI * 2
  const gap = ((((to - from + Math.PI) % full) + full) % full) - Math.PI
  return from + gap * share
}
