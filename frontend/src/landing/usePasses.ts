import { useCallback, useEffect, useState } from 'react'

import { onFrame } from '../motion/frameLoop.ts'
import { DURATION } from '../motion/tokens.ts'

const ROTATE_AT = DURATION.pass + DURATION.rest / 2
const SECOND_PASS_AT = DURATION.pass + DURATION.rest
const END_AT = SECOND_PASS_AT + DURATION.pass

/** Starts and stops gently, and moves evenly in between. */
function glide(share: number): number {
  return (1 - Math.cos(Math.PI * Math.min(share, 1))) / 2
}

/** How far down the page the lamp is, from 0 to 1: down, a rest, and back up. */
export function lampAt(elapsed: number): number {
  if (elapsed <= SECOND_PASS_AT) return glide(elapsed / DURATION.pass)
  return 1 - glide((elapsed - SECOND_PASS_AT) / DURATION.pass)
}

interface PassesOptions {
  /** Show the credentials without any travelling. */
  still: boolean
  /** Put the lamp somewhere between the top (0) and the bottom (1) of the page. */
  onLamp: (share: number) => void
  /** The credentials found by the first pass have been replaced. */
  onRotate: () => void
}

/**
 * The product in five seconds: one pass that finds, a rest in which the credentials are
 * rotated, and a second pass that proves it. It plays once; `replay` starts it again.
 */
export function usePasses({ still, onLamp, onRotate }: PassesOptions) {
  const [run, setRun] = useState(0)
  const [finishedRun, setFinishedRun] = useState(-1)

  useEffect(() => {
    if (still) return
    let elapsed = 0
    const stop = onFrame(({ delta }) => {
      const before = elapsed
      elapsed += delta
      onLamp(lampAt(elapsed))
      if (before < ROTATE_AT && elapsed >= ROTATE_AT) onRotate()
      if (elapsed >= END_AT) {
        setFinishedRun(run)
        stop()
      }
    })
    return stop
  }, [run, still, onLamp, onRotate])

  const replay = useCallback(() => {
    setRun((current) => current + 1)
  }, [])

  return { finished: still || finishedRun === run, replay }
}
