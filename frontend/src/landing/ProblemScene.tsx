const STATEMENTS = [
  'Someone commits a password',
  'Someone else deletes the line',
  'The password still works, and the history still has it',
]

/** Blue turns to night while three sentences take turns in the middle of the screen. */
export function ProblemScene() {
  return (
    <section data-theme="dark" aria-label="Why it matters" className="problem text-fg">
      <div className="problem-stage">
        {STATEMENTS.map((statement) => (
          <p
            key={statement}
            className="problem-line px-gutter font-display text-headline font-medium tracking-tighter text-balance"
          >
            {statement}
          </p>
        ))}
      </div>
    </section>
  )
}
