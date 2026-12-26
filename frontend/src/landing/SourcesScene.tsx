import { useState } from 'react'

import { TickRing } from '../components/TickRing.tsx'
import { DotGlobe } from './art/DotGlobe.tsx'

const SOURCES = [
  {
    name: 'Git',
    where: 'Repositories on GitHub, GitLab, Bitbucket or any Git host',
    reads: ['The current files', 'The full history', 'Any branch'],
  },
  {
    name: 'Kubernetes',
    where: 'The namespaces you allow in a cluster',
    reads: ['ConfigMaps', 'Credentials typed into workloads', 'Leaky annotations', 'Stale Secrets'],
  },
  {
    name: 'AWS',
    where: 'An account, through a read-only policy',
    reads: ['Old and unused access keys', 'Secrets that never rotate', 'Files in S3 buckets'],
  },
] as const

function Arrow({ back = false }: { back?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={back ? 'rotate-180' : undefined}>
      <path d="m9 5 7 7-7 7" />
    </svg>
  )
}

/** Where Sentinel looks, one source at a time, on a globe that turns to it. */
export function SourcesScene() {
  const [place, setPlace] = useState(0)
  const source = SOURCES[place] ?? SOURCES[0]

  function move(step: number) {
    setPlace((place + step + SOURCES.length) % SOURCES.length)
  }

  return (
    <section
      id="sources"
      aria-labelledby="sources-heading"
      className="sources-chapter landing-anchor px-gutter pb-section"
    >
      <h2
        id="sources-heading"
        className="mb-14 max-w-3xl font-display text-headline font-normal tracking-tighter text-balance"
      >
        One view of every place secrets end up
      </h2>
      <div className="sources">
        <div data-theme="dark" aria-hidden="true" className="sources-oval bg-surface text-fg">
          <p>
            <span>Reads only</span>
            <br />
            what you allow
          </p>
          <div className="sources-dial">
            <TickRing className="loop turning" />
            <DotGlobe place={place} places={SOURCES.length} className="sources-globe" />
          </div>
          <p className="hand">one place at a time</p>
        </div>
        <div className="sources-panel">
          <div
            key={source.name}
            data-theme="purple"
            aria-live="polite"
            className="sources-card bg-bg text-fg"
          >
            <h3 className="font-display text-headline font-normal tracking-tighter">
              {source.name}
            </h3>
            <p className="mt-2">{source.where}</p>
            <ul className="mt-8">
              {source.reads.map((item) => (
                <li key={item} className="chip">
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div className="sources-buttons">
            <button
              type="button"
              aria-label="Previous source"
              className="round-button"
              onClick={() => {
                move(-1)
              }}
            >
              <Arrow back />
            </button>
            <button
              type="button"
              aria-label="Next source"
              className="round-button"
              onClick={() => {
                move(1)
              }}
            >
              <Arrow />
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
