import { useCallback, useRef } from 'react'

import { FOLLOW } from '../../motion/tokens.ts'
import { globeDots, turnTowards, type Dot } from './dots.ts'
import { useDrawing, type Canvas } from './useDrawing.ts'

const DOTS = 9000
/** How far the light around the chosen place reaches, as the cosine of an angle. */
const LIT_FROM = 0.86
const NEARLY_THERE = 0.002
/** The chosen place sits a little above the middle. */
const TIP = 0.35

/** A globe of dots that turns to one of `places` spots and lights it up. Only decoration. */
export function DotGlobe({
  place,
  places,
  className,
}: {
  place: number
  places: number
  className?: string
}) {
  const turned = useRef(0)
  const dots = useRef<Dot[] | null>(null)
  const goal = (place / places) * Math.PI * 2

  const draw = useCallback(
    ({ context, width, height }: Canvas, passage: number, delta: number) => {
      dots.current ??= globeDots(DOTS)
      const share = 1 - Math.exp(-delta / FOLLOW.gliding)
      turned.current = turnTowards(turned.current, goal, share)
      const moving = Math.abs(turnTowards(turned.current, goal, 1) - turned.current) > NEARLY_THERE

      const radius = Math.min(width, height) * 0.47
      const angle = turned.current + (passage - 0.5) * 0.7
      const [sin, cos] = [Math.sin(angle), Math.cos(angle)]
      const [sinTip, cosTip] = [Math.sin(TIP), Math.cos(TIP)]
      const [sinGoal, cosGoal] = [Math.sin(goal), Math.cos(goal)]

      for (const dot of dots.current) {
        // Turned about the axis, then tipped towards the viewer.
        const x = dot.x * cos - dot.z * sin
        const level = dot.x * sin + dot.z * cos
        const y = dot.y * cosTip - level * sinTip
        const z = dot.y * sinTip + level * cosTip
        if (z < 0) continue

        const nearness = (dot.x * sinGoal + dot.z * cosGoal) * 0.94 + dot.y * 0.34
        const light = Math.max(0, (nearness - LIT_FROM) / (1 - LIT_FROM))
        if (!dot.land && light < 0.25) continue
        const alpha = Math.min(1, light > 0 ? 0.55 + z * 0.45 : 0.18 + z * 0.65)
        context.fillStyle =
          light > 0
            ? `rgb(161 255 98 / ${alpha.toFixed(2)})`
            : `rgb(244 244 244 / ${(alpha * 0.55).toFixed(2)})`
        const size = 1.4 + z * 1.1 + light * 2.8
        context.fillRect(width / 2 + x * radius, height / 2 - y * radius, size, size)
      }
      return moving
    },
    [goal],
  )
  const canvasRef = useDrawing(draw)
  return <canvas ref={canvasRef} aria-hidden="true" className={className} />
}
