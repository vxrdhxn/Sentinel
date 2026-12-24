import { SeverityBadge } from '../components/Badge.tsx'
import { Button } from '../components/Button.tsx'
import { SECRET_TYPE_LABELS } from '../findings/format.ts'
import type { ExampleLine } from './exampleFile.ts'
import type { Inspection } from './inspection.ts'
import { riskWidth } from './riskWidth.ts'

interface InspectionNotesProps {
  lines: readonly ExampleLine[]
  inspection: Inspection
  onRotate: (id: string) => void
}

/** What the lamp has found so far, and the one thing to do about each. */
export function InspectionNotes({ lines, inspection, onRotate }: InspectionNotesProps) {
  const found = lines.flatMap(({ secret }, index) => {
    const state = secret && inspection[secret.id]
    return secret && state && state !== 'hidden' ? [{ secret, state, line: index + 1 }] : []
  })

  return (
    <ul aria-label="Found by the lamp" className="divide-y divide-border">
      {found.map(({ secret, state, line }) => {
        const label = SECRET_TYPE_LABELS[secret.type]
        return (
          <li key={secret.id} className="note flex items-center justify-between gap-4 py-3">
            <div className="min-w-0">
              <p
                className="font-display text-lg leading-tight font-semibold"
                style={{ fontVariationSettings: riskWidth(secret.risk) }}
              >
                {label}
              </p>
              <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                {state === 'exposed' && <SeverityBadge severity={secret.severity} />}
                <span>
                  Risk {secret.risk}, line {line}
                </span>
              </p>
            </div>
            {state === 'verified' ? (
              <span className="shrink-0 text-sm font-medium text-verified-ink">Proven gone</span>
            ) : (
              <Button
                aria-disabled={state === 'rotated'}
                aria-label={state === 'rotated' ? `${label} rotated` : `Rotate ${label}`}
                className="shrink-0 aria-disabled:border-dashed aria-disabled:text-muted"
                onClick={() => {
                  onRotate(secret.id)
                }}
              >
                {state === 'rotated' ? 'Rotated' : 'Rotate'}
              </Button>
            )}
          </li>
        )
      })}
    </ul>
  )
}
