/** Geometry of a ring of slabs, like dominoes stood in a circle. Drawn by SlabFan. */

type Point3 = readonly [number, number, number]
export type Point = readonly [number, number]

/** Lengths are in ring radii, angles in radians. */
export interface FanShape {
  count: number
  /** How far each slab reaches along the radius, sideways, and up. */
  length: number
  thickness: number
  height: number
  /** How far each slab leans over, like a fallen domino. */
  lean: number
  /** How far the ring is tipped towards the viewer: 0 is from the side, a quarter turn from above. */
  tilt: number
}

export interface Face {
  /** Four corners. The first and last are nearest the middle of the ring. */
  points: readonly [Point, Point, Point, Point]
  /** Which slab it belongs to, from 0 to 1 around the ring. */
  around: number
  /** How directly it faces the viewer, from 0 to 1. */
  facing: number
}

const VIEW_DISTANCE = 4

/** Corners as [along the radius, sideways, up], and which way the face looks. */
const FACES: readonly { corners: readonly [Point3, Point3, Point3, Point3]; normal: Point3 }[] = [
  {
    corners: [
      [-1, 1, -1],
      [1, 1, -1],
      [1, 1, 1],
      [-1, 1, 1],
    ],
    normal: [0, 1, 0],
  },
  {
    corners: [
      [-1, -1, -1],
      [1, -1, -1],
      [1, -1, 1],
      [-1, -1, 1],
    ],
    normal: [0, -1, 0],
  },
  {
    corners: [
      [-1, -1, 1],
      [1, -1, 1],
      [1, 1, 1],
      [-1, 1, 1],
    ],
    normal: [0, 0, 1],
  },
  {
    corners: [
      [-1, -1, -1],
      [1, -1, -1],
      [1, 1, -1],
      [-1, 1, -1],
    ],
    normal: [0, 0, -1],
  },
  {
    corners: [
      [1, -1, -1],
      [1, 1, -1],
      [1, 1, 1],
      [1, -1, 1],
    ],
    normal: [1, 0, 0],
  },
  {
    corners: [
      [-1, -1, -1],
      [-1, 1, -1],
      [-1, 1, 1],
      [-1, -1, 1],
    ],
    normal: [-1, 0, 0],
  },
]

/** Every visible face, farthest slab first, so drawing them in order looks right. */
export function fanFaces(shape: FanShape, turn: number): Face[] {
  const [sinLean, cosLean] = [Math.sin(shape.lean), Math.cos(shape.lean)]
  const [sinTilt, cosTilt] = [Math.sin(shape.tilt), Math.cos(shape.tilt)]

  const slabs = Array.from({ length: shape.count }, (_, index) => {
    const angle = turn + (index / shape.count) * Math.PI * 2
    const [sin, cos] = [Math.sin(angle), Math.cos(angle)]

    /** Turns a direction of the slab into one of the view: right, down, away. */
    function toView([along, side, up]: Point3): Point3 {
      const sideways = side * cosLean - up * sinLean
      const upwards = side * sinLean + up * cosLean
      const x = along * cos - sideways * sin
      const z = along * sin + sideways * cos
      return [x, -(upwards * cosTilt + z * sinTilt), z * cosTilt - upwards * sinTilt]
    }

    const depth = toView([1, 0, 0])[2]
    const faces = FACES.flatMap(({ corners, normal }): Face[] => {
      const facing = -toView(normal)[2]
      if (facing <= 0) return []
      const project = ([along, side, up]: Point3): Point => {
        const [x, y, z] = toView([
          1 + (along * shape.length) / 2,
          (side * shape.thickness) / 2,
          (up * shape.height) / 2,
        ])
        const scale = VIEW_DISTANCE / (VIEW_DISTANCE + z)
        return [x * scale, y * scale]
      }
      const [first, second, third, fourth] = corners
      return [
        {
          points: [project(first), project(second), project(third), project(fourth)],
          around: index / shape.count,
          facing,
        },
      ]
    })
    return { depth, faces }
  })

  return slabs.sort((a, b) => b.depth - a.depth).flatMap((slab) => slab.faces)
}
