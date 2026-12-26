import { useEffect, useRef, type RefObject } from 'react'

import { useEffectsTier, type EffectsTier } from '../../motion/effectsTier.ts'
import { onFrame } from '../../motion/frameLoop.ts'

/** Pixels drawn per CSS pixel, at most. */
const MOST_DETAIL: Record<EffectsTier, number> = { high: 2, medium: 1.5, low: 1.5 }

export interface Canvas {
  context: CanvasRenderingContext2D
  width: number
  height: number
}

/**
 * Draws on a canvas while it is on screen. `draw` gets how far the canvas has travelled up
 * the screen, from 0 to 1, and the milliseconds since the last frame. It returns whether it
 * is still moving by itself; otherwise the next drawing waits until the page scrolls.
 */
export function useDrawing(
  draw: (canvas: Canvas, passage: number, delta: number) => boolean,
): RefObject<HTMLCanvasElement | null> {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const tier = useEffectsTier()

  useEffect(() => {
    const element = canvasRef.current
    // jsdom has neither.
    if (!element || !('IntersectionObserver' in window) || !('ResizeObserver' in window)) return
    const context = element.getContext('2d')
    if (!context) return

    const still = tier === 'low'
    let canvas: Canvas = { context, width: 0, height: 0 }
    let drawnAt: number | null = null
    let moving = true
    let stopFrames: (() => void) | null = null

    function render(delta: number) {
      if (!element || canvas.width === 0) return
      const box = element.getBoundingClientRect()
      const passage = still ? 0.5 : (innerHeight - box.top) / (innerHeight + box.height)
      if (!moving && passage === drawnAt) return
      drawnAt = passage
      canvas.context.clearRect(0, 0, canvas.width, canvas.height)
      moving = draw(canvas, passage, still ? Infinity : delta)
    }

    /** Also clears the canvas, so it is drawn again at once. */
    function fit() {
      if (!element || !context) return
      const detail = Math.min(devicePixelRatio, MOST_DETAIL[tier])
      const { clientWidth: width, clientHeight: height } = element
      if (width === canvas.width && height === canvas.height) return
      element.width = Math.round(width * detail)
      element.height = Math.round(height * detail)
      context.setTransform(detail, 0, 0, detail, 0, 0)
      canvas = { context, width, height }
      moving = true
      render(0)
    }

    // Canvases further down the page cost nothing until they are reached.
    const sizes = new ResizeObserver(() => {
      if (stopFrames) fit()
    })
    sizes.observe(element)

    const sight = new IntersectionObserver(([entry]) => {
      stopFrames?.()
      stopFrames = null
      if (entry?.isIntersecting !== true) return
      stopFrames = onFrame(({ delta }) => {
        render(delta)
      })
      fit()
    })
    sight.observe(element)

    return () => {
      sizes.disconnect()
      sight.disconnect()
      stopFrames?.()
    }
  }, [draw, tier])

  return canvasRef
}
