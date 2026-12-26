import type { ReactNode } from 'react'

import { SlabFan } from './art/SlabFan.tsx'

/** Made up, and shortened: real fingerprints are 64 characters and never shown. */
const FINGERPRINT = '7c1e 04ab 9d52 …'

type Icon = 'search' | 'bolt' | 'check' | 'lock'

const ICONS: Record<Icon, string> = {
  search: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13Zm4.8 11.3L20 20',
  bolt: 'M13 3 5 14h6l-1 7 8-11h-6l1-7Z',
  check: 'm5 12.5 4.5 4.5L19 7.5',
  lock: 'M6 11h12v9H6Zm2.5 0V8a3.5 3.5 0 0 1 7 0v3',
}

const STEPS: { icon: Icon; title: string; points: string[]; art: ReactNode }[] = [
  {
    icon: 'search',
    title: 'Finds it wherever it hides',
    points: [
      'Current files and the full Git history',
      'ConfigMaps, workloads and annotations',
      'AWS keys, stale secrets and S3 files',
    ],
    art: <SlabFan look="sweep" className="step-art step-art-wide" />,
  },
  {
    icon: 'bolt',
    title: 'Says which one to fix first',
    points: [
      'A risk out of 100, with its reasons',
      'An owner from the CODEOWNERS file',
      'The same secret linked everywhere',
    ],
    art: <SlabFan look="glass" className="step-art" />,
  },
  {
    icon: 'check',
    title: 'Proves that the fix worked',
    points: [
      'Steps to fix each type of secret',
      'The next scan looks for it again',
      'It reopens if it ever comes back',
    ],
    art: (
      <div aria-hidden="true" className="step-art step-proof">
        <p data-state="gone">
          <span>DB_PASSWORD:</span> plum-anchor-tide
        </p>
        <p>
          <span>DB_PASSWORD:</span> {'${DB_PASSWORD}'}
        </p>
        <p data-state="proven">Proven gone</p>
      </div>
    ),
  },
  {
    icon: 'lock',
    title: 'Keeps none of your secrets',
    points: [
      'One-way fingerprints, never the values',
      'Scans only read, and change nothing',
      'Your own servers and your own database',
    ],
    art: (
      <div aria-hidden="true" className="step-art step-print">
        <p>plum-anchor-tide</p>
        <p>{FINGERPRINT}</p>
      </div>
    ),
  },
]

/** The turn of the page: from the problem to what Sentinel does about it, in four cards. */
export function PlatformScene() {
  return (
    <section
      id="how-it-works"
      data-theme="light"
      aria-labelledby="platform-heading"
      className="curtain landing-anchor bg-bg text-accent"
    >
      <div className="arrival">
        <SlabFan look="frost" className="arrival-art" />
        <p className="arrival-text font-display text-display font-medium tracking-tighter">
          This is where
          <br />
          Sentinel comes in.
        </p>
      </div>

      <div className="mx-auto max-w-6xl px-gutter pb-section">
        <h2
          id="platform-heading"
          className="max-w-2xl pb-20 font-display text-display font-medium tracking-tighter"
        >
          Built to follow a secret from leak to proof
        </h2>
        <ol className="steps">
          {STEPS.map((step) => (
            <li key={step.title} className="step bg-surface">
              {step.art}
              <div className="step-text">
                <span aria-hidden="true" className="step-icon">
                  <svg viewBox="0 0 24 24">
                    <path d={ICONS[step.icon]} />
                  </svg>
                </span>
                <h3 className="mt-auto max-w-xs font-display text-headline font-medium tracking-tighter text-balance">
                  {step.title}
                </h3>
                <ul className="step-points text-sm">
                  {step.points.map((point) => (
                    <li key={point}>{point}</li>
                  ))}
                </ul>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
