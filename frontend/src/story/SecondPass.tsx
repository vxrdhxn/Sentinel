import { useCallback, useEffect, useMemo, useReducer } from 'react'

import { Button } from '../components/Button.tsx'
import { useEffectsTier } from '../motion/effectsTier.ts'
import { EXAMPLE_LINES } from './exampleFile.ts'
import {
  countInState,
  createInspectionReducer,
  inspectionStage,
  startInspection,
  type Inspection,
  type Stage,
} from './inspection.ts'
import { InspectionNotes } from './InspectionNotes.tsx'
import { InspectionSheet } from './InspectionSheet.tsx'
import { useLamp } from './useLamp.ts'

const LAST_LINE = EXAMPLE_LINES.length - 1

/** The lamp travels here by itself, so the first credential glows without any instructions. */
const OPENING_LINE = EXAMPLE_LINES.findIndex((line) => line.secret !== undefined)

interface Message {
  title: string
  detail: string
}

function messageFor(stage: Stage, inspection: Inspection): Message {
  const exposed = countInState(inspection, 'exposed')
  const messages: Record<Stage, Message> = {
    searching: {
      title: 'Drag the lamp down the page.',
      detail: 'Credentials look like any other text until something reads every line.',
    },
    found: {
      title: `${String(exposed)} credentials, in plain sight.`,
      detail: 'Rotate them, so the leaked values stop working.',
    },
    unproven: {
      title: 'Rotated. Not proven.',
      detail:
        'Sentinel does not take a fix on trust. Bring the lamp back over the page to check it.',
    },
    remaining: {
      title: `${String(exposed)} still ${exposed === 1 ? 'glows' : 'glow'}.`,
      detail: 'The second pass finds what was missed. Rotate it, then check again.',
    },
    clear: {
      title: 'Nothing glows.',
      detail: 'Each fix is proven by a second scan. If a credential comes back, it is reopened.',
    },
  }
  return messages[stage]
}

/** The signature moment: find credentials with a lamp, rotate them, and prove they are gone. */
export function SecondPass() {
  const reducer = useMemo(() => createInspectionReducer(EXAMPLE_LINES), [])
  const [inspection, dispatch] = useReducer(reducer, EXAMPLE_LINES, startInspection)
  const instant = useEffectsTier() === 'low'

  const onCross = useCallback((from: number, to: number) => {
    dispatch({ type: 'cross', from, to })
  }, [])
  const { lampRef, litPageRef, goalLine, moveTo, jumpTo } = useLamp({
    lineCount: EXAMPLE_LINES.length,
    instant,
    onCross,
  })

  useEffect(() => {
    moveTo(OPENING_LINE, 'gliding')
  }, [moveTo])

  const stage = inspectionStage(inspection)
  const message = messageFor(stage, inspection)

  function restart() {
    // Return the lamp first: restarting before would read every line on the way.
    jumpTo(0)
    dispatch({ type: 'restart' })
    moveTo(OPENING_LINE, 'gliding')
  }

  function readAgain() {
    moveTo(goalLine > LAST_LINE / 2 ? 0 : LAST_LINE, 'gliding')
  }

  return (
    <section aria-label="How Sentinel works" className="@container">
      <div className="grid gap-x-10 gap-y-6 @3xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <InspectionSheet
          lines={EXAMPLE_LINES}
          inspection={inspection}
          lampRef={lampRef}
          litPageRef={litPageRef}
          goalLine={goalLine}
          onMove={(line) => {
            moveTo(line, 'held')
          }}
        />

        <div className="@3xl:pt-6">
          <div aria-live="polite" className="min-h-32">
            <p className="font-display text-title font-semibold tracking-tight text-balance">
              {message.title}
            </p>
            <p className="mt-2 max-w-prose text-muted">{message.detail}</p>
          </div>
          {(stage === 'unproven' || stage === 'clear') && (
            <Button
              variant="primary"
              className="mt-4"
              onClick={stage === 'clear' ? restart : readAgain}
            >
              {stage === 'clear' ? 'Start again' : 'Run the second pass'}
            </Button>
          )}
          <div className="mt-6">
            <InspectionNotes
              lines={EXAMPLE_LINES}
              inspection={inspection}
              onRotate={(id) => {
                dispatch({ type: 'rotate', id })
              }}
            />
          </div>
        </div>
      </div>
    </section>
  )
}
