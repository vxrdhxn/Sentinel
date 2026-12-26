import { DURATION } from '../motion/tokens.ts'

/** The keyframes of the growing rays, in index.html. */
const GROW = 'ray-grow'

/** Milliseconds until the last ray of the mark is there. */
function untilDrawn(screen: HTMLElement): number {
  // Not in jsdom.
  if (typeof screen.getAnimations !== 'function') return 0
  const left = screen
    .getAnimations({ subtree: true })
    .filter((animation) => (animation as CSSAnimation).animationName === GROW)
    .map(
      (animation) =>
        Number(animation.effect?.getComputedTiming().endTime ?? 0) -
        Number(animation.currentTime ?? 0),
    )
  return Math.max(0, ...left)
}

function wantsLessMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

function open(screen: HTMLElement, duration: number) {
  screen.dataset.state = 'leaving'
  // The landing page holds its own entrance until now (styles/landing.css).
  delete document.documentElement.dataset.loading
  setTimeout(() => {
    screen.remove()
  }, duration)
}

/**
 * Takes away the loading screen of index.html once the first page is there. Only the landing
 * page waits for the whole intro: nobody should have to watch it on the way to their work.
 */
export function finishLoading(): void {
  const screen = document.getElementById('loading')
  if (!screen || screen.dataset.state !== undefined) return
  if (wantsLessMotion()) {
    open(screen, 0)
    return
  }
  const onLandingPage = document.querySelector('.hero') !== null
  screen.dataset.state = 'landing'
  setTimeout(
    () => {
      open(screen, DURATION.reveal)
    },
    onLandingPage ? untilDrawn(screen) : 0,
  )
}
