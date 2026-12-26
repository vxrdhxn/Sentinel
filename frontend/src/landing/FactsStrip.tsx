import { useState } from 'react'

type Mark = 'rings' | 'petals' | 'cone' | 'nested' | 'grid' | 'orbit'

const FACTS: readonly { mark: Mark; value: string; label: string }[] = [
  { mark: 'petals', value: '3 sources', label: 'Git, Kubernetes and AWS' },
  { mark: 'rings', value: '0 values', label: 'stored: only a fingerprint' },
  { mark: 'cone', value: '0 to 100', label: 'risk, with its reasons' },
  { mark: 'grid', value: '7 types', label: 'of secret told apart' },
  { mark: 'nested', value: '3 roles', label: 'viewer, analyst and admin' },
  { mark: 'orbit', value: 'Apache 2.0', label: 'open source, on your servers' },
]

function MarkLines({ mark }: { mark: Mark }) {
  const steps = [0, 1, 2, 3]
  if (mark === 'petals') {
    return Array.from({ length: 10 }, (_, index) => (
      <circle key={index} cx="24" cy="8" r="6" transform={`rotate(${String(index * 36)} 24 24)`} />
    ))
  }
  if (mark === 'rings') {
    return steps.map((step) => <circle key={step} cx="24" cy="24" r={6 + step * 5} />)
  }
  if (mark === 'cone') {
    return steps.map((step) => (
      <ellipse key={step} cx="24" cy={10 + step * 9} rx={21 - step * 5} ry={6 - step * 1.3} />
    ))
  }
  if (mark === 'nested') {
    return steps.map((step) => <circle key={step} cx="24" cy={24 + step * 4} r={21 - step * 5} />)
  }
  if (mark === 'grid') {
    return steps.map((step) => <ellipse key={step} cx="24" cy="24" rx={21 - step * 6} ry="21" />)
  }
  return steps.map((step) => (
    <ellipse
      key={step}
      cx="24"
      cy="24"
      rx="21"
      ry="8"
      transform={`rotate(${String(step * 45)} 24 24)`}
    />
  ))
}

function FactList({ repeated = false }: { repeated?: boolean }) {
  return (
    <ul aria-hidden={repeated} className="strip-list">
      {FACTS.map((fact) => (
        <li key={fact.value} className="flex items-center gap-4">
          <svg viewBox="0 0 48 48" aria-hidden="true" className="strip-mark">
            <MarkLines mark={fact.mark} />
          </svg>
          <span>
            <span className="block text-title font-medium tracking-tight">{fact.value}</span>
            <span className="text-sm text-muted">{fact.label}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}

/** A strip of facts that passes by. It can be paused, and stands still for reduced motion. */
export function FactsStrip() {
  const [paused, setPaused] = useState(false)
  return (
    <section
      data-theme="electric"
      aria-label="Sentinel in numbers"
      className="overflow-x-clip bg-bg pt-10 pb-24 text-fg"
    >
      <div className="strip" data-paused={paused}>
        <FactList />
        <FactList repeated />
      </div>
      <p className="mt-6 px-gutter text-center">
        <button
          type="button"
          onClick={() => {
            setPaused(!paused)
          }}
          className="strip-pause text-sm text-muted"
        >
          {paused ? 'Play' : 'Pause'}
        </button>
      </p>
    </section>
  )
}
