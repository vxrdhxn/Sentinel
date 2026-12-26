const VALUE = 'plum-anchor-tide'
/** Made up, and shortened: real fingerprints are 64 characters and never shown. */
const FINGERPRINT = '7c1e 04ab 9d52 …'

const PROMISES = [
  {
    title: 'Its hands stay off.',
    text: 'Scans only read. Clusters and cloud accounts are never changed.',
  },
  {
    title: 'AI is optional.',
    text: 'If you turn it on, a model sees where a finding is and how risky, never the secret.',
  },
  {
    title: 'Everyone has a role.',
    text: 'Viewers look, analysts work through findings, admins decide what is scanned.',
  },
  {
    title: 'It is yours to run.',
    text: 'Open source under Apache 2.0, on your own servers, with your own database.',
  },
]

/** The value goes in; only a fingerprint stays. */
export function TrustScene() {
  return (
    <section
      aria-labelledby="trust-heading"
      className="border-t border-border px-gutter py-section"
    >
      <h2
        id="trust-heading"
        className="max-w-4xl text-headline font-semibold tracking-tight text-balance"
      >
        A list of every secret would be the worst leak of all. So it keeps none.
      </h2>
      <figure className="mt-12">
        <div className="press">
          <p className="press-value">
            <span className="sr-only">The secret: </span>
            {VALUE}
          </p>
          <p className="press-print">
            <span className="sr-only">What is kept: </span>
            {FINGERPRINT}
          </p>
        </div>
        <figcaption className="mt-4 max-w-prose text-sm text-muted">
          Sentinel keeps a one-way fingerprint, which is enough to recognise the same secret
          somewhere else and useless for signing in with it.
        </figcaption>
      </figure>
      <dl className="mt-16 grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
        {PROMISES.map((promise) => (
          <div key={promise.title} className="border-t border-control pt-4">
            <dt className="font-display text-xl font-semibold tracking-tight">{promise.title}</dt>
            <dd className="mt-2 text-muted">{promise.text}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
