import { useState, type CSSProperties, type ReactNode } from 'react'

import { Burst } from '../components/Burst.tsx'
import { TickRing } from '../components/TickRing.tsx'
import { Choice } from '../story/Choice.tsx'
import { stepsTo } from './wheel.ts'

interface Step {
  tab: string
  title: string
  text: string
  theme: 'dark' | 'light' | 'purple'
  picture: ReactNode
}

const STEPS: readonly Step[] = [
  {
    tab: 'Find',
    title: 'Finds it wherever it hides',
    text: 'Files and the full Git history, cluster ConfigMaps, and AWS keys and buckets.',
    theme: 'dark',
    picture: (
      <pre>
        {'3  image: payments\n4  environment:\n'}
        <mark>{'5  PASS: plum-tide'}</mark>
        {'\n6  CACHE_TTL: 300'}
      </pre>
    ),
  },
  {
    tab: 'Rank',
    title: 'Says which one to fix first',
    text: 'A risk out of 100 with its reasons, and an owner from the CODEOWNERS file.',
    theme: 'light',
    picture: (
      <span className="step-dial">
        <TickRing />
        <b>88</b>
      </span>
    ),
  },
  {
    tab: 'Prove',
    title: 'Proves that the fix worked',
    text: 'The next scan looks for it again, and it reopens if it ever comes back.',
    theme: 'dark',
    picture: (
      <span className="step-proof">
        <s>plum-anchor-tide</s>
        <b>Proven gone</b>
      </span>
    ),
  },
  {
    tab: 'Protect',
    title: 'Never shows your secrets',
    text: 'One-way fingerprints instead of values, on your own servers and your own database.',
    theme: 'purple',
    picture: <span className="step-print">7c1e 04ab 9d52</span>,
  },
]

/** Three times round, so the circle is full and the cards beside the middle one always show. */
const PLACES = STEPS.length * 3

const TABS = STEPS.map((step, index) => ({ value: String(index), label: step.tab }))

/** How it works, as cards on a wheel. The one in the middle is the one being read. */
export function StepsScene() {
  // Counts on past the last card, so the wheel always takes the short way round.
  const [turn, setTurn] = useState(0)
  const middle = ((turn % PLACES) + PLACES) % PLACES
  const chosen = middle % STEPS.length

  return (
    <section
      id="how-it-works"
      aria-labelledby="steps-heading"
      className="steps landing-anchor pt-section"
    >
      <h2
        id="steps-heading"
        className="mx-auto max-w-3xl px-gutter text-center font-display text-headline font-normal tracking-tighter text-balance"
      >
        Follows a secret from leak to proof
      </h2>
      <div className="steps-tabs px-gutter">
        <Choice
          legend="What Sentinel does"
          options={TABS}
          value={String(chosen)}
          onChange={(value) => {
            setTurn(turn + stepsTo(chosen, Number(value), STEPS.length))
          }}
        />
      </div>
      <div className="arc" aria-live="polite">
        <div className="arc-turn" style={{ '--turn': turn } as CSSProperties}>
          {Array.from({ length: PLACES }, (_, place) => {
            const step = STEPS[place % STEPS.length]
            if (!step) return null
            return (
              <article
                key={place}
                aria-hidden={place !== middle}
                data-theme={step.theme}
                className="arc-card text-fg"
                style={{ '--place': place } as CSSProperties}
              >
                <Burst className="arc-burst" />
                <h3 className="font-display text-title font-normal tracking-tight text-balance">
                  {step.title}
                </h3>
                <p className="mt-3 text-sm text-balance">{step.text}</p>
                <div aria-hidden="true" className="arc-picture">
                  {step.picture}
                </div>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}
