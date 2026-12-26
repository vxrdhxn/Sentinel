import {
  useCallback,
  useEffect,
  useMemo,
  useReducer,
  type CSSProperties,
  type PointerEvent,
} from 'react'

import { useEffectsTier } from '../motion/effectsTier.ts'
import {
  createInspectionReducer,
  inspectionStage,
  startInspection,
  type Inspection,
  type Stage,
} from '../story/inspection.ts'
import { LineText } from '../story/LineText.tsx'
import { LAMP_LINES, useLamp } from '../story/useLamp.ts'
import { EnterLinks } from './EnterLinks.tsx'
import { HERO_LINES, HERO_LINES_ON_PHONES } from './heroSheet.ts'
import { usePasses } from './usePasses.ts'

const LAST_LINE = HERO_LINES.length - 1
/** The highest line where the whole lamp is on the page. */
const TOP_LINE = (LAMP_LINES - 1) / 2
const FIRST_SECRET = HERO_LINES.findIndex((line) => line.secret !== undefined)
const SHEET_SIZE = {
  '--hero-lines': HERO_LINES.length,
  '--lamp-lines': LAMP_LINES,
} as CSSProperties

const CAPTIONS: Record<Stage, string> = {
  searching: 'First pass: reading every line.',
  found: 'Three credentials, in plain sight.',
  unproven: 'Rotated. Not proven yet.',
  remaining: 'Second pass: reading it all again.',
  clear: 'Nothing glows. Proven gone.',
}

/** The page behind the headline. It is drawn as paper, and again as the lamp shows it. */
function HeroSheet({ inspection, lit }: { inspection: Inspection; lit: boolean }) {
  const proven = inspectionStage(inspection) === 'clear'
  return (
    <>
      <div aria-hidden="true" className="hero-wall">
        {HERO_LINES.map((line, index) => {
          const state = line.secret && inspection[line.secret.id]
          return (
            <div
              key={index}
              className="hero-line"
              data-heading={line.text.startsWith('#')}
              data-wide={index >= HERO_LINES_ON_PHONES}
            >
              <code>
                <LineText line={line} state={state} />
              </code>
              {lit && line.secret && (state === 'exposed' || state === 'hidden') && (
                <span className="hero-reading">Risk {line.secret.risk}</span>
              )}
            </div>
          )
        })}
      </div>
      <div className="hero-copy px-gutter">
        <h1 className="font-display text-display font-semibold tracking-tight">
          Finds leaked credentials.
          <br />
          Proves they are <span className={proven ? 'hero-proven' : undefined}>gone.</span>
        </h1>
        <p className={`mt-6 max-w-md text-lg ${lit ? '' : 'text-muted'}`}>
          Sentinel reads your repositories, clusters and cloud account for passwords and keys, and
          follows each one until a second look finds nothing.
        </p>
        <div className="mt-8">
          <EnterLinks lit={lit} />
        </div>
      </div>
    </>
  )
}

/** The first screen: the lamp reads the page twice, then follows the mouse. */
export function HeroScene() {
  const reducer = useMemo(() => createInspectionReducer(HERO_LINES), [])
  const [inspection, dispatch] = useReducer(reducer, HERO_LINES, startInspection)
  const still = useEffectsTier() === 'low'

  const onCross = useCallback((from: number, to: number) => {
    dispatch({ type: 'cross', from, to })
  }, [])
  const { lampRef, litPageRef, moveTo, jumpTo } = useLamp({
    lineCount: HERO_LINES.length,
    instant: still,
    onCross,
  })

  const onLamp = useCallback(
    (share: number) => {
      moveTo(TOP_LINE + share * (LAST_LINE - TOP_LINE), 'held')
    },
    [moveTo],
  )
  const onRotate = useCallback(() => {
    HERO_LINES.forEach(({ secret }) => {
      if (secret) dispatch({ type: 'rotate', id: secret.id })
    })
  }, [])
  const { finished, replay } = usePasses({ still, onLamp, onRotate })

  // Without motion, the lamp has already read the page and rests on what it found.
  useEffect(() => {
    if (!still) return
    jumpTo(LAST_LINE)
    jumpTo(FIRST_SECRET)
  }, [still, jumpTo])

  function followMouse(event: PointerEvent<HTMLElement>) {
    if (!finished || still || event.pointerType !== 'mouse') return
    const box = event.currentTarget.getBoundingClientRect()
    moveTo(((event.clientY - box.top) / box.height) * HERO_LINES.length - 0.5, 'gliding')
  }

  function leakAgain() {
    jumpTo(TOP_LINE)
    dispatch({ type: 'restart' })
    replay()
  }

  return (
    <section
      aria-label="What Sentinel does"
      className="hero"
      style={SHEET_SIZE}
      onPointerMove={followMouse}
    >
      <HeroSheet inspection={inspection} lit={false} />
      <div ref={lampRef} aria-hidden="true" inert className="hero-lamp">
        <div className="hero-window">
          <div ref={litPageRef} className="hero-view">
            <HeroSheet inspection={inspection} lit />
          </div>
        </div>
      </div>
      <p className="hero-caption px-gutter text-sm">
        <span className="bg-bg px-2 py-1">{CAPTIONS[inspectionStage(inspection)]}</span>
        {finished && !still && (
          <button type="button" onClick={leakAgain} className="hero-again bg-bg px-2 py-1">
            Leak them again
          </button>
        )}
      </p>
    </section>
  )
}
