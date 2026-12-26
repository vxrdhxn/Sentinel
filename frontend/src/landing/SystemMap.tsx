const SOURCES = [
  { name: 'Git', detail: 'Cloned for the scan, then deleted' },
  { name: 'Kubernetes', detail: 'Gets and lists, never changes' },
  { name: 'AWS', detail: 'Through a read-only policy' },
]

const CORE = [
  { name: 'Scanners', detail: 'Gitleaks, your own rules, and plugins' },
  { name: 'Analysis', detail: 'Context, exposure, risk and owner' },
  { name: 'Reconciling', detail: 'Compares each scan with the ones before it' },
  { name: 'PostgreSQL', detail: 'Keeps the findings, never the secret values' },
]

const READERS = [
  { name: 'Dashboard', detail: 'Findings, trends and governance' },
  { name: 'Command line and CI', detail: 'Stops a build when it should' },
  { name: 'REST API and Python', detail: 'The same data the dashboard uses' },
  { name: 'Webhooks and commits', detail: 'Results sent as scans finish' },
]

interface Part {
  name: string
  detail: string
}

function Outside({ title, parts }: { title: string; parts: Part[] }) {
  return (
    <div className="map-side">
      <h3 className="text-sm text-muted">{title}</h3>
      <ul>
        {parts.map((part) => (
          <li key={part.name} className="map-part">
            <p className="font-display text-xl font-semibold tracking-tight">{part.name}</p>
            <p className="mt-1 text-sm text-muted">{part.detail}</p>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** What runs, what it reads, and who reads it. */
export function SystemMap() {
  return (
    <section
      id="inside"
      aria-labelledby="inside-heading"
      className="landing-anchor border-t border-border py-section"
    >
      <div className="px-gutter">
        <h2 id="inside-heading" className="text-headline font-semibold tracking-tight">
          Inside the lamp.
        </h2>
        <p className="mt-4 max-w-prose text-muted">
          All of it runs on your own servers, with Docker Compose or on Kubernetes.
        </p>
      </div>
      <div className="map mt-12 px-gutter">
        <Outside title="It reads" parts={SOURCES} />
        <div className="map-core bg-lamp-room text-lamp-bright">
          <h3 className="text-sm text-lamp-text">Sentinel</h3>
          <ol>
            {CORE.map((part) => (
              <li key={part.name} className="map-stage">
                <p className="font-display text-xl font-semibold tracking-tight">{part.name}</p>
                <p className="mt-1 text-sm text-lamp-text">{part.detail}</p>
              </li>
            ))}
          </ol>
        </div>
        <Outside title="It answers" parts={READERS} />
      </div>
      <p className="mt-12 px-gutter text-sm text-muted">
        Built with Python and FastAPI, PostgreSQL, Gitleaks, React and TypeScript. Measured with
        Prometheus and OpenTelemetry.
      </p>
    </section>
  )
}
