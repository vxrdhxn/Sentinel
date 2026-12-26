import { useCallback } from 'react'

import { fanFaces, type Face, type FanShape, type Point } from './slabs.ts'
import { useDrawing, type Canvas } from './useDrawing.ts'

interface Look {
  shape: FanShape
  /** The ring's radius, as a share of the canvas width or height, whichever fits. */
  size: { ofWidth: number; ofHeight: number }
  /** Where the middle of the ring is on the canvas. */
  centre: readonly [number, number]
  /** Colours at the inner and outer end of a face, and of its edges. */
  colours: (face: Face) => { inner: string; outer: string; edge: string }
  /** Light adds up where slabs overlap, for glass in the dark. */
  glowing?: boolean
}

function hsl(hue: number, saturation: number, light: number, alpha: number): string {
  return `hsl(${hue.toFixed(0)} ${saturation.toFixed(0)}% ${light.toFixed(0)}% / ${alpha.toFixed(2)})`
}

const LOOKS = {
  /** Frosted blue on a pale page. */
  frost: {
    shape: { count: 26, length: 0.72, thickness: 0.09, height: 0.34, lean: 0.42, tilt: 0.86 },
    size: { ofWidth: 0.36, ofHeight: 0.62 },
    centre: [0.5, 0.52],
    colours: ({ facing }) => ({
      inner: hsl(226, 100, 62 + facing * 12, 0.78),
      outer: hsl(226, 100, 90 + facing * 5, 0.55),
      edge: hsl(226, 100, 98, 0.75),
    }),
  },
  /** Thin coloured glass, from cyan over violet to peach around the ring. */
  glass: {
    shape: { count: 34, length: 1.05, thickness: 0.025, height: 0.42, lean: 0.75, tilt: 1.12 },
    size: { ofWidth: 0.34, ofHeight: 0.34 },
    centre: [0.5, 0.5],
    colours: ({ around, facing }) => {
      const wave = (1 - Math.cos(around * Math.PI * 2)) / 2
      const hue = 188 + wave * 200
      return {
        inner: hsl(hue + 24, 92, 74 + facing * 8, 0.8),
        outer: hsl(hue, 95, 66 + facing * 14, 0.55),
        edge: hsl(hue, 100, 96, 0.8),
      }
    },
  },
  /** The same glass from close by, reaching over the edge. */
  sweep: {
    shape: { count: 40, length: 1.2, thickness: 0.02, height: 0.4, lean: 0.9, tilt: 0.7 },
    size: { ofWidth: 0.72, ofHeight: 0.95 },
    centre: [0.78, 0.16],
    colours: ({ around, facing }) => {
      const wave = (1 - Math.cos(around * Math.PI * 4)) / 2
      const hue = 172 + wave * 90
      return {
        inner: hsl(hue + 30, 90, 80 + facing * 6, 0.75),
        outer: hsl(hue, 90, 62 + facing * 16, 0.5),
        edge: hsl(hue, 100, 97, 0.9),
      }
    },
  },
  /** Dark glass with bright edges. */
  night: {
    shape: { count: 24, length: 1.1, thickness: 0.03, height: 0.62, lean: 0.62, tilt: 0.62 },
    size: { ofWidth: 0.42, ofHeight: 0.8 },
    centre: [0.5, 0.5],
    colours: ({ around, facing }) => {
      const hue = 236 + Math.sin(around * Math.PI * 4) * 34
      return {
        inner: hsl(hue, 85, 30, 0.05 + facing * 0.12),
        outer: hsl(hue, 90, 52, 0.12 + facing * 0.24),
        edge: hsl(hue, 100, 72, 0.6),
      }
    },
    glowing: true,
  },
} satisfies Record<string, Look>

const TURN = Math.PI * 0.55

function drawFan({ context, width, height }: Canvas, look: Look, passage: number) {
  const { ofWidth, ofHeight } = look.size
  const radius = Math.max(width * ofWidth, Math.min(height * ofHeight, width * ofWidth * 2.3))
  const [left, top] = [width * look.centre[0], height * look.centre[1]]
  context.globalCompositeOperation = look.glowing === true ? 'lighter' : 'source-over'
  context.lineWidth = 1
  context.lineJoin = 'round'

  for (const face of fanFaces(look.shape, passage * TURN)) {
    const place = ([x, y]: Point): [number, number] => [left + x * radius, top + y * radius]
    const [innerStart, outerStart, outerEnd, innerEnd] = face.points
    const [a, b, c, d] = [place(innerStart), place(outerStart), place(outerEnd), place(innerEnd)]
    const colours = look.colours(face)
    const fill = context.createLinearGradient(
      (a[0] + d[0]) / 2,
      (a[1] + d[1]) / 2,
      (b[0] + c[0]) / 2,
      (b[1] + c[1]) / 2,
    )
    fill.addColorStop(0, colours.inner)
    fill.addColorStop(1, colours.outer)
    context.beginPath()
    context.moveTo(...a)
    context.lineTo(...b)
    context.lineTo(...c)
    context.lineTo(...d)
    context.closePath()
    context.fillStyle = fill
    context.fill()
    context.strokeStyle = colours.edge
    context.stroke()
  }
}

/** A ring of glass slabs that turns as the page scrolls. Only decoration. */
export function SlabFan({ look, className }: { look: keyof typeof LOOKS; className?: string }) {
  const draw = useCallback(
    (canvas: Canvas, passage: number) => {
      drawFan(canvas, LOOKS[look], passage)
      return false
    },
    [look],
  )
  const canvasRef = useDrawing(draw)
  return <canvas ref={canvasRef} aria-hidden="true" className={className} />
}
