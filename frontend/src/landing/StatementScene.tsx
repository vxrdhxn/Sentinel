import { Fragment, type CSSProperties } from 'react'

const STATEMENT =
  'Someone commits a password. Someone else deletes the line. The password still works, and the history still has it.'
const TURN = 'Deleting is not fixing.'

/** Words light up one after another as the paragraph is scrolled past the lamp. */
export function StatementScene() {
  const words = STATEMENT.split(' ')
  return (
    <section aria-label="Why it matters" className="px-gutter py-section">
      <p className="statement max-w-5xl font-display text-headline font-semibold tracking-tight">
        {words.map((word, index) => (
          <Fragment key={index}>
            <span
              className="statement-word"
              style={{ '--at': index / words.length } as CSSProperties}
            >
              {word}
            </span>{' '}
          </Fragment>
        ))}
      </p>
      <p className="mt-10 font-display text-display font-semibold tracking-tight">{TURN}</p>
    </section>
  )
}
