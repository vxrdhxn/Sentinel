import type { ReactNode } from 'react'

import { LivenessBadge, ScanStatusBadge, SeverityBadge, StatusBadge } from '../components/Badge.tsx'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { SelectField, TextField } from '../components/Field.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { SEVERITIES, STATUSES } from '../findings/filters.ts'
import { useEffectsTier } from '../motion/effectsTier.ts'
import { DURATION } from '../motion/tokens.ts'
import { SCAN_STATUSES } from '../scans/filters.ts'

const COLOURS = [
  { name: 'Black', className: 'bg-bg', meaning: 'Background' },
  { name: 'White', className: 'bg-fg', meaning: 'Text' },
  { name: 'Card', className: 'bg-surface', meaning: 'Cards' },
  { name: 'Grey', className: 'bg-control', meaning: 'Outlines' },
  { name: 'Purple', className: 'bg-accent', meaning: 'Actions and choices' },
  { name: 'Red', className: 'bg-glow', meaning: 'Exposed credential' },
  { name: 'Neon green', className: 'bg-verified', meaning: 'Proven gone' },
  { name: 'Pink', className: 'bg-danger', meaning: 'Errors and deletion' },
]

const LIVENESS = ['active', 'inactive', 'unknown'] as const

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-4 border-t border-border py-8 md:grid-cols-[12rem_1fr]">
      <h2 className="font-medium">{title}</h2>
      <div className="min-w-0">{children}</div>
    </section>
  )
}

/** Development reference for the design system. Open /foundation.html with `npm run dev`. */
export function FoundationSheet() {
  const tier = useEffectsTier()

  return (
    <main className="mx-auto max-w-6xl px-gutter py-10">
      <div className="mb-10 flex flex-wrap items-end justify-between gap-6">
        <h1 className="text-display font-normal tracking-tight">Design sheet</h1>
      </div>

      <Section title="Colour">
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-8">
          {COLOURS.map((colour) => (
            <li key={colour.name} className="text-sm">
              <span className={`block h-20 border border-control ${colour.className}`} />
              <span className="mt-2 block font-medium">{colour.name}</span>
              <span className="text-muted">{colour.meaning}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Type">
        <p className="[font-family:var(--font-risk)] text-headline font-bold [font-stretch:125%]">
          Wider is riskier
        </p>
        <p className="[font-family:var(--font-risk)] text-headline [font-stretch:62%]">
          Narrow can wait
        </p>
        <p className="mt-4 max-w-prose">
          Body text is Inter Tight. It carries explanations, labels and anything longer than a line.
        </p>
        <p className="mt-2 font-mono text-sm">config/settings.py:12</p>
      </Section>

      <Section title="Buttons">
        <div className="flex flex-wrap gap-3">
          <Button variant="primary">Primary</Button>
          <Button>Secondary</Button>
          <Button variant="danger">Delete</Button>
          <Button disabled>Disabled</Button>
          <Button variant="primary" loading>
            Saving…
          </Button>
        </div>
      </Section>

      <Section title="Fields">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Default" placeholder="Team or person" hint="A hint sits below." />
          <TextField label="With an error" defaultValue="name@" error="Enter a valid email." />
          <TextField label="Disabled" disabled defaultValue="Not editable" />
          <SelectField label="Select">
            <option>All</option>
          </SelectField>
        </div>
      </Section>

      <Section title="Labels">
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {SEVERITIES.map((severity) => (
              <SeverityBadge key={severity} severity={severity} />
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            {STATUSES.map((status) => (
              <StatusBadge key={status} status={status} />
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            {SCAN_STATUSES.map((status) => (
              <ScanStatusBadge key={status} status={status} />
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            {LIVENESS.map((liveness) => (
              <LivenessBadge key={liveness} liveness={liveness} />
            ))}
          </div>
        </div>
      </Section>

      <Section title="States">
        <div className="grid gap-4 lg:grid-cols-3">
          <LoadingState />
          <EmptyState title="Nothing here yet" description="What will appear, and how to start." />
          <ErrorState onRetry={() => undefined} />
        </div>
      </Section>

      <Section title="Motion">
        <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
          {Object.entries(DURATION).map(([name, milliseconds]) => (
            <div key={name}>
              <dt className="text-muted">{name}</dt>
              <dd className="font-mono">{milliseconds} ms</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 text-sm">
          Effects tier on this device: <strong>{tier}</strong>
        </p>
      </Section>
    </main>
  )
}
