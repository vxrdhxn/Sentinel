import { useState } from 'react'

import { Button } from '../components/Button.tsx'

const VALUE = 'plum-anchor-tide'

/** Made-up locations, labelled as an example on the page. */
const COPIES = [
  { place: 'payments', location: 'docker-compose.yml:6' },
  { place: 'refund-desk', location: 'config/settings.py:31' },
  { place: 'infrastructure', location: 'modules/db/main.tf:44' },
  { place: 'production cluster', location: 'configmap/payments' },
]

/** The same secret in several places is one problem with one fix. */
export function CopiesScene() {
  const [rotated, setRotated] = useState(false)

  return (
    <section
      aria-labelledby="copies-heading"
      className="@container border-t border-border px-gutter py-section"
    >
      <div className="grid gap-10 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div>
          <h2 id="copies-heading" className="text-headline font-semibold tracking-tight">
            Four findings.
            <br />
            One password.
          </h2>
          <p className="mt-4 max-w-prose text-muted">
            Sentinel recognises the same secret across repositories and clusters, without storing
            it. Rotate it once, and every copy is useless.
          </p>
          <Button
            className="mt-6"
            variant={rotated ? 'secondary' : 'primary'}
            onClick={() => {
              setRotated(!rotated)
            }}
          >
            {rotated ? 'Leak it again' : 'Rotate it once'}
          </Button>
        </div>

        <figure className="min-w-0">
          <ul aria-live="polite" className="font-mono text-sm">
            {COPIES.map((copy) => (
              <li
                key={copy.place}
                className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b border-border py-4"
              >
                <span className="min-w-0">
                  <span className="text-muted">{copy.place}</span>
                  <br />
                  {copy.location}
                </span>
                <span
                  className={
                    rotated
                      ? 'text-muted line-through'
                      : 'bg-glow px-1 text-glow-fg transition-colors duration-(--motion-base)'
                  }
                >
                  {VALUE}
                </span>
              </li>
            ))}
          </ul>
          <figcaption className="mt-3 text-xs text-muted">Example, not a real password</figcaption>
        </figure>
      </div>
    </section>
  )
}
