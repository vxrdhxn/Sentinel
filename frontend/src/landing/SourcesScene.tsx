import { useState } from 'react'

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
      data-theme="dark"
      aria-labelledby="sources-heading"
      className="sources landing-anchor bg-bg text-fg"
    >
      <DotGlobe place={place} places={SOURCES.length} className="sources-globe" />
      <h2
        id="sources-heading"
        className="relative mx-auto max-w-3xl px-gutter text-center font-display text-headline font-medium tracking-tighter text-balance text-muted"
      >
        One view of every place secrets end up
      </h2>
      <div className="sources-text px-gutter">
        <div aria-live="polite" className="sources-card">
          <h3 className="font-display text-headline font-medium tracking-tighter">{source.name}</h3>
          <p className="mt-2 text-muted">{source.where}</p>
          <ul key={source.name} className="mt-6 space-y-3 font-medium">
            {source.reads.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="mt-8 flex gap-3">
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
    </section>
  )
}
