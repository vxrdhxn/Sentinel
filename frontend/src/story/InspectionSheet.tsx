import type { CSSProperties, KeyboardEvent, PointerEvent, RefObject } from 'react'

import { EXAMPLE_FILE_NAME, type ExampleLine } from './exampleFile.ts'
import type { Inspection, SecretState } from './inspection.ts'
import { LAMP_LINES } from './useLamp.ts'

const LINES_PER_PAGE_KEY = 4
const LAMP_SIZE = { '--lamp-lines': LAMP_LINES } as CSSProperties

const STATE_DESCRIPTIONS: Record<SecretState, string> = {
  hidden: 'not read yet',
  exposed: 'exposed credential',
  rotated: 'rotated, not proven yet',
  verified: 'proven gone',
}

interface LineTextProps {
  line: ExampleLine
  state: SecretState | undefined
}

/** A line of the file. A credential is its own element, so it can glow or be replaced. */
function LineText({ line, state }: LineTextProps) {
  if (!line.secret) return line.text
  const { value, replacement } = line.secret
  const fixed = state === 'rotated' || state === 'verified'
  return (
    <>
      {line.text.replace(value, '')}
      <span key={String(fixed)} className="sheet-value" data-state={state}>
        {fixed ? replacement : value}
      </span>
    </>
  )
}

interface InspectionSheetProps {
  lines: readonly ExampleLine[]
  inspection: Inspection
  lampRef: RefObject<HTMLDivElement | null>
  litPageRef: RefObject<HTMLDivElement | null>
  goalLine: number
  onMove: (line: number) => void
}

/**
 * The page and the lamp. The page is drawn twice: once as paper, and once as the lamp shows
 * it, visible only through the lamp's window.
 */
export function InspectionSheet({
  lines,
  inspection,
  lampRef,
  litPageRef,
  goalLine,
  onMove,
}: InspectionSheetProps) {
  const stateOf = (line: ExampleLine) => (line.secret ? inspection[line.secret.id] : undefined)

  function lineAt(event: { clientY: number; currentTarget: HTMLElement }): number {
    const box = event.currentTarget.getBoundingClientRect()
    return ((event.clientY - box.top) / box.height) * lines.length - 0.5
  }

  /** A mouse can drag from anywhere. A finger must hold the lamp, so the page still scrolls. */
  function startDrag(event: PointerEvent<HTMLDivElement>) {
    const holdsLamp = (event.target as Element).closest('[role=slider]') !== null
    if (event.pointerType === 'touch' && !holdsLamp) return
    event.currentTarget.setPointerCapture(event.pointerId)
    onMove(lineAt(event))
  }

  function drag(event: PointerEvent<HTMLDivElement>) {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) onMove(lineAt(event))
  }

  function moveByKey(event: KeyboardEvent) {
    const destinations: Record<string, number> = {
      ArrowDown: goalLine + 1,
      ArrowRight: goalLine + 1,
      ArrowUp: goalLine - 1,
      ArrowLeft: goalLine - 1,
      PageDown: goalLine + LINES_PER_PAGE_KEY,
      PageUp: goalLine - LINES_PER_PAGE_KEY,
      Home: 0,
      End: lines.length - 1,
    }
    const destination = destinations[event.key]
    if (destination === undefined) return
    event.preventDefault()
    onMove(destination)
  }

  const goal = lines[goalLine]
  const goalState = goal ? stateOf(goal) : undefined
  const lampText = `Line ${String(goalLine + 1)} of ${String(lines.length)}${
    goalState === undefined ? '' : `, ${STATE_DESCRIPTIONS[goalState]}`
  }`

  return (
    <figure className="sheet-frame min-w-0">
      <figcaption className="mb-2 flex justify-between gap-4 text-xs text-muted">
        <span className="font-mono">{EXAMPLE_FILE_NAME}</span>
        <span>Example, not real credentials</span>
      </figcaption>
      <div
        onPointerDown={startDrag}
        onPointerMove={drag}
        onClick={(event) => {
          onMove(lineAt(event))
        }}
        className="sheet"
        style={LAMP_SIZE}
      >
        <ol aria-label={`Example ${EXAMPLE_FILE_NAME}`}>
          {lines.map((line, index) => {
            const state = stateOf(line)
            return (
              <li key={line.text} className="sheet-line" data-state={state}>
                <span aria-hidden="true" className="sheet-number">
                  {index + 1}
                </span>
                <code>
                  <LineText line={line} state={state} />
                </code>
                {state !== undefined && state !== 'hidden' && (
                  <span className="sr-only"> ({STATE_DESCRIPTIONS[state]})</span>
                )}
              </li>
            )
          })}
        </ol>

        <div
          ref={lampRef}
          role="slider"
          tabIndex={0}
          aria-label="Inspection lamp"
          aria-orientation="vertical"
          aria-valuemin={1}
          aria-valuemax={lines.length}
          aria-valuenow={goalLine + 1}
          aria-valuetext={lampText}
          onKeyDown={moveByKey}
          data-lit={goalState === 'exposed' || goalState === 'hidden'}
          className="lamp"
        >
          <div aria-hidden="true" className="lamp-window">
            <div ref={litPageRef} className="lamp-view">
              {lines.map((line, index) => {
                const state = stateOf(line)
                return (
                  <div key={line.text} className="sheet-line" data-state={state}>
                    <span className="sheet-number">{index + 1}</span>
                    <code>
                      <LineText line={line} state={state} />
                    </code>
                    {line.secret && (state === 'exposed' || state === 'hidden') && (
                      <span className="lamp-reading">Risk {line.secret.risk}</span>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
          <span aria-hidden="true" className="lamp-grip" />
        </div>
      </div>
    </figure>
  )
}
