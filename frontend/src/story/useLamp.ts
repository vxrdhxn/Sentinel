import { useCallback, useEffect, useRef, useState } from 'react'

import { onFrame } from '../motion/frameLoop.ts'
import { FOLLOW } from '../motion/tokens.ts'

/** How many lines the lamp lights, centred on its position. */
export const LAMP_LINES = 3
const LINES_ABOVE_CENTRE = (LAMP_LINES - 1) / 2

function moveByLines(element: HTMLElement | null, lines: number): void {
  if (element) element.style.transform = `translateY(calc(var(--line) * ${lines.toFixed(3)}))`
}

/** Close enough to the goal to stop, in lines. */
const SETTLED = 0.004

interface LampOptions {
  lineCount: number
  /** Jump instead of travelling (reduced motion and small devices). */
  instant: boolean
  /** The lamp's centre moved from one line to another. */
  onCross: (from: number, to: number) => void
}

/**
 * A lamp that follows a goal line. Its position is in lines, with fractions. Frames write two
 * transforms and nothing else, so moving the lamp neither re-renders React nor restyles the
 * page: the lamp goes one way, and the lit page inside it goes the other way to stay put.
 */
export function useLamp({ lineCount, instant, onCross }: LampOptions) {
  const lampRef = useRef<HTMLDivElement>(null)
  const litPageRef = useRef<HTMLDivElement>(null)
  const position = useRef(0)
  const goal = useRef(0)
  const follow = useRef<number>(FOLLOW.gliding)
  const stopFollowing = useRef<(() => void) | null>(null)
  const [goalLine, setGoalLine] = useState(0)

  const place = useCallback(
    (next: number) => {
      const from = Math.round(position.current)
      const to = Math.round(next)
      position.current = next
      moveByLines(lampRef.current, next - LINES_ABOVE_CENTRE)
      moveByLines(litPageRef.current, LINES_ABOVE_CENTRE - next)
      if (from !== to) onCross(from, to)
    },
    [onCross],
  )

  const stop = useCallback(() => {
    stopFollowing.current?.()
    stopFollowing.current = null
  }, [])

  const moveTo = useCallback(
    (line: number, pace: keyof typeof FOLLOW) => {
      goal.current = Math.min(Math.max(line, 0), lineCount - 1)
      follow.current = FOLLOW[pace]
      setGoalLine(Math.round(goal.current))
      if (instant) {
        stop()
        place(goal.current)
        return
      }
      stopFollowing.current ??= onFrame(({ delta }) => {
        const gap = goal.current - position.current
        if (Math.abs(gap) < SETTLED) {
          place(goal.current)
          stop()
          return
        }
        place(position.current + gap * (1 - Math.exp(-delta / follow.current)))
      })
    },
    [instant, lineCount, place, stop],
  )

  /** Put the lamp on a line at once. */
  const jumpTo = useCallback(
    (line: number) => {
      stop()
      goal.current = line
      setGoalLine(line)
      place(line)
    },
    [place, stop],
  )

  useEffect(() => stop, [stop])

  return { lampRef, litPageRef, goalLine, moveTo, jumpTo }
}
