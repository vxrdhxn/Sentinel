import { useId, useState, type CSSProperties } from 'react'

import { POLICIES, violations } from './policies.ts'

const DAYS = 10

function formatDays(day: number): string {
  return day === 1 ? '1 day' : `${String(day)} days`
}

/** Policies with deadlines. Dragging the day forward shows which ones break, and when. */
export function GovernanceScene() {
  const [day, setDay] = useState(3)
  const sliderId = useId()

  return (
    <section
      aria-labelledby="governance-heading"
      className="@container border-t border-border px-gutter py-section"
    >
      <div className="grid gap-10 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div>
          <h2 id="governance-heading" className="text-headline font-semibold tracking-tight">
            A deadline that notices.
          </h2>
          <p className="mt-4 max-w-prose text-muted">
            Set how long a finding may stay open, or go without an owner, across every source.
            Sentinel lists what falls short, oldest first.
          </p>
        </div>

        <figure className="min-w-0">
          <div className="flex items-baseline justify-between gap-4">
            <label htmlFor={sliderId} className="text-sm text-muted">
              Three findings, still open after
            </label>
            <output htmlFor={sliderId} className="font-display text-title font-semibold">
              {formatDays(day)}
            </output>
          </div>
          <input
            id={sliderId}
            type="range"
            min={0}
            max={DAYS}
            value={day}
            aria-valuetext={formatDays(day)}
            onChange={(event) => {
              setDay(Number(event.target.value))
            }}
            className="day-slider mt-3 w-full"
          />
          <ul aria-live="polite" className="mt-6">
            {POLICIES.map((policy) => {
              const late = violations(policy, day)
              return (
                <li key={policy.name} className="border-t border-border py-4">
                  <p className="flex flex-wrap justify-between gap-x-6 gap-y-1">
                    <span className="font-medium">{policy.name}</span>
                    <span className={late > 0 ? 'font-medium text-danger' : 'text-muted'}>
                      {late > 0 ? `${String(late)} too late` : 'Met'}
                    </span>
                  </p>
                  <div
                    aria-hidden="true"
                    className="deadline mt-3"
                    data-late={late > 0}
                    style={
                      { '--day': day / DAYS, '--deadline': policy.days / DAYS } as CSSProperties
                    }
                  />
                </li>
              )
            })}
          </ul>
          <figcaption className="mt-2 text-xs text-muted">
            Example findings, with policies Sentinel recommends
          </figcaption>
        </figure>
      </div>
    </section>
  )
}
