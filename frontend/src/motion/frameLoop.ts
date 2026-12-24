/**
 * The app's only requestAnimationFrame loop. Everything that animates per frame subscribes
 * here, so all of it sees the same clock and nothing runs when nobody is listening.
 */

export interface Frame {
  /** Milliseconds, from the browser's animation clock. */
  time: number
  /** Milliseconds since the previous frame, capped so a paused tab does not cause a jump. */
  delta: number
}

type FrameListener = (frame: Frame) => void

const MAX_DELTA = 50

const listeners = new Set<FrameListener>()
let requestId: number | null = null
let previousTime: number | null = null

function runFrame(time: number): void {
  const delta = previousTime === null ? 0 : Math.min(time - previousTime, MAX_DELTA)
  previousTime = time
  requestId = requestAnimationFrame(runFrame)
  listeners.forEach((listener) => {
    listener({ time, delta })
  })
}

function stop(): void {
  if (requestId !== null) cancelAnimationFrame(requestId)
  requestId = null
  previousTime = null
}

/** Call `listener` on every frame. Browsers pause frames in hidden tabs. Returns a cleanup. */
export function onFrame(listener: FrameListener): () => void {
  listeners.add(listener)
  requestId ??= requestAnimationFrame(runFrame)
  return () => {
    listeners.delete(listener)
    if (listeners.size === 0) stop()
  }
}
