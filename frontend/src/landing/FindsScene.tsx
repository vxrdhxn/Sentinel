const KINDS = [
  'cloud credentials',
  'database passwords',
  'API keys',
  'private keys',
  'access tokens',
  'authentication tokens',
  'whatever your rules describe',
]

/** A long list that lights up line by line as it passes the middle of the screen. */
export function FindsScene() {
  return (
    <section data-theme="dark" aria-labelledby="finds-heading" className="finds bg-bg text-fg">
      <h2
        id="finds-heading"
        className="finds-title font-display text-display font-medium tracking-tighter"
      >
        Finds
      </h2>
      <ul className="font-display text-display font-medium tracking-tighter">
        {KINDS.map((kind) => (
          <li key={kind} className="finds-kind">
            {kind}
          </li>
        ))}
      </ul>
    </section>
  )
}
