const REASONS = [
  {
    title: 'Nothing slips through',
    text: 'Deleting a line does not delete the leak. Sentinel reads the whole history, not only what is there today.',
  },
  {
    title: 'No guessing',
    text: 'Every score lists its reasons: what the secret opens, who can read it, and what the file runs.',
  },
  {
    title: 'No loose ends',
    text: 'A finding stays open until a scan proves the fix, with an owner and a deadline until then.',
  },
]

const WORKS_WITH = [
  'GitHub',
  'GitLab',
  'Bitbucket',
  'Kubernetes',
  'AWS',
  'Jenkins',
  'Gitleaks',
  'OpenAPI',
]

function Names({ repeated = false }: { repeated?: boolean }) {
  return (
    <ul aria-hidden={repeated}>
      {WORKS_WITH.map((name) => (
        <li key={name}>{name}</li>
      ))}
    </ul>
  )
}

export function WhyScene() {
  return (
    <section aria-labelledby="why-heading" className="why px-gutter py-section">
      <p aria-hidden="true" className="hand why-note">
        Why Sentinel?
      </p>
      <div className="min-w-0">
        <h2
          id="why-heading"
          className="max-w-3xl font-display text-headline font-normal tracking-tighter text-balance"
        >
          For teams who want to know that a secret is gone, not hope so
        </h2>
        <dl className="mt-16">
          {REASONS.map((reason) => (
            <div key={reason.title} className="reason">
              <dt className="font-medium">{reason.title}</dt>
              <dd className="text-muted">{reason.text}</dd>
            </div>
          ))}
        </dl>
        <h3 className="names-title">
          <span className="chip">Works with</span>
        </h3>
        <div className="names">
          <div className="names-pass loop">
            <Names />
            <Names repeated />
          </div>
        </div>
      </div>
    </section>
  )
}
