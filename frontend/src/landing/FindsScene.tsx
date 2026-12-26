import { Burst } from '../components/Burst.tsx'
import { TickRing } from '../components/TickRing.tsx'

const KINDS = [
  'Cloud credentials',
  'Database passwords',
  'API keys',
  'Private keys',
  'Access tokens',
  'Authentication tokens',
  'Whatever your rules describe',
]

function KindList({ repeated = false }: { repeated?: boolean }) {
  return (
    <ul aria-hidden={repeated}>
      {KINDS.map((kind) => (
        <li key={kind} className="kind">
          <span className="chip">Finds</span>
          {kind}
        </li>
      ))}
    </ul>
  )
}

/** A purple card about what is kept, and a dark oval where everything it finds passes by. */
export function FindsScene() {
  return (
    <section aria-label="What it finds, and what it keeps" className="duo px-gutter pb-section">
      <div data-theme="purple" className="duo-card bg-bg text-fg">
        <p className="hand">It keeps</p>
        <h2 className="font-display text-headline font-normal tracking-tighter">
          None of your secrets
        </h2>
        <div aria-hidden="true" className="duo-mark">
          <TickRing className="loop turning" />
          <Burst />
        </div>
        <p>Only a one-way fingerprint is stored. Scans read, and change nothing.</p>
      </div>
      <div data-theme="dark" className="oval bg-surface text-fg">
        <p className="oval-top">
          <span>Seven types</span>
          <br />
          of secret, told apart
        </p>
        <div className="kinds">
          <div className="kinds-pass loop">
            <KindList />
            <KindList repeated />
          </div>
        </div>
        <p aria-hidden="true" className="oval-bottom hand">
          and your own rules!
        </p>
      </div>
    </section>
  )
}
