import { useState } from 'react'

import type { ExposureLevel } from '../api/types.ts'
import { SeverityBadge } from '../components/Badge.tsx'
import { SECRET_TYPE_LABELS } from '../findings/format.ts'
import { Choice } from './Choice.tsx'
import {
  CERTAIN_POINTS,
  EXPOSURE_POINTS,
  HIGH_IMPACT_POINTS,
  severityOf,
  TYPE_POINTS,
  type ScoredType,
} from './riskModel.ts'
import { riskWidth } from './riskWidth.ts'

const TYPES = Object.keys(TYPE_POINTS) as ScoredType[]

const EXPOSURES: { value: ExposureLevel; label: string }[] = [
  { value: 'local', label: 'One laptop' },
  { value: 'internal', label: 'The company' },
  { value: 'public', label: 'Everyone' },
]

const FILES = [
  { value: false, label: 'Ordinary code' },
  { value: true, label: 'Deployment or CI' },
]

/** What makes a credential risky, with the scorer's real weights. Wider type, higher score. */
export function RiskScene() {
  const [type, setType] = useState<ScoredType>('generic_credential')
  const [exposure, setExposure] = useState<ExposureLevel>('internal')
  const [deployed, setDeployed] = useState(false)

  const shares = [
    { label: 'What it opens', points: TYPE_POINTS[type], most: 30 },
    { label: 'Who can read it', points: EXPOSURE_POINTS[exposure], most: 25 },
    { label: 'Certainty', points: CERTAIN_POINTS, most: 20 },
    { label: 'What the file runs', points: deployed ? HIGH_IMPACT_POINTS : 0, most: 15 },
  ]
  const score = shares.reduce((sum, share) => sum + share.points, 0)

  return (
    <section aria-labelledby="risk-heading" className="px-gutter py-section">
      <h2 id="risk-heading" className="text-headline font-semibold tracking-tight">
        It says which one to fix first.
      </h2>
      <p className="mt-4 max-w-prose text-muted">
        The wider the name, the higher the risk. Change what leaked and watch it move.
      </p>

      <div aria-live="polite" className="mt-10">
        <span
          className="risk-type block font-display text-headline font-bold tracking-tight"
          style={{ fontVariationSettings: riskWidth(score) }}
        >
          {SECRET_TYPE_LABELS[type]}
        </span>
        <span className="mt-3 flex items-center gap-3">
          <SeverityBadge severity={severityOf(score)} />
          <span className="font-mono tabular-nums">Risk {score} of 100</span>
        </span>
      </div>

      <div className="mt-10 grid gap-10 xl:grid-cols-2">
        <div className="space-y-6">
          <Choice
            legend="What leaked"
            options={TYPES.map((value) => ({ value, label: SECRET_TYPE_LABELS[value] }))}
            value={type}
            onChange={setType}
          />
          <Choice
            legend="Who can read the repository"
            options={EXPOSURES}
            value={exposure}
            onChange={setExposure}
          />
          <Choice
            legend="Which file it is in"
            options={FILES}
            value={deployed}
            onChange={setDeployed}
          />
        </div>

        <div className="text-sm">
          <dl className="space-y-4">
            {shares.map((share) => (
              <div key={share.label} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
                <dt>{share.label}</dt>
                <dd className="font-mono tabular-nums">
                  {share.points} of {share.most}
                </dd>
                <dd aria-hidden="true" className="col-span-2 h-1 bg-surface-muted">
                  <div
                    className="risk-share h-full bg-fg"
                    style={{ transform: `scaleX(${String(share.points / share.most)})` }}
                  />
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-4 text-muted">Where it was found adds up to 10 more, outside Git.</p>
        </div>
      </div>
    </section>
  )
}
