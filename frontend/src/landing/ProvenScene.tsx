import { Burst } from '../components/Burst.tsx'

const HISTORY = [
  { day: 'Monday', what: 'Found in docker-compose.yml, line 6' },
  { day: 'Monday', what: 'Owner: payments, from CODEOWNERS' },
  { day: 'Tuesday', what: 'Password rotated, line removed' },
  { day: 'Tuesday', what: 'Second scan: nothing left' },
]

/** Three words across the screen, and the finding they are about. */
export function ProvenScene() {
  return (
    <section
      data-theme="dark"
      aria-labelledby="proven-heading"
      className="proven bg-surface text-fg"
    >
      <h2
        id="proven-heading"
        className="proven-words px-gutter font-display text-display font-normal tracking-tighter"
      >
        <span>Found</span> <span>Fixed</span> <span>Proven</span>
      </h2>
      <div className="proven-stack">
        <span aria-hidden="true" className="proven-back" />
        <span aria-hidden="true" className="proven-back" />
        <figure className="proven-card">
          <ol className="bg-bg">
            {HISTORY.map((entry) => (
              <li key={entry.what}>
                <span className="text-muted">{entry.day}</span>
                {entry.what}
              </li>
            ))}
          </ol>
          <figcaption>
            Database credential, proven gone
            <Burst className="size-6" />
          </figcaption>
        </figure>
      </div>
    </section>
  )
}
