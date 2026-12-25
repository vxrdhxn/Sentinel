interface FigureProps {
  label: string
  value: number
  hint: string
  /** The one figure to read first. */
  lead?: boolean
}

function Figure({ label, value, hint, lead = false }: FigureProps) {
  return (
    <div className="figure" data-lead={lead}>
      <dt className="text-sm font-medium">{label}</dt>
      {/* Keyed by its value, so a new number is read in by the lamp. */}
      <dd key={value} className="figure-value" data-quiet={value === 0}>
        {value}
      </dd>
      <dd className="text-xs text-muted">{hint}</dd>
    </div>
  )
}

interface DashboardFiguresProps {
  openUrgent: number
  total: number
  resolved: number
}

export function DashboardFigures({ openUrgent, total, resolved }: DashboardFiguresProps) {
  return (
    <section aria-label="Summary">
      <dl className="figures">
        <Figure
          lead
          label="Open critical/high"
          value={openUrgent}
          hint="Critical or high, still discovered or confirmed"
        />
        <Figure label="Total findings" value={total} hint="Across all targets and statuses" />
        <Figure label="Resolved" value={resolved} hint="Remediated or marked false positive" />
      </dl>
    </section>
  )
}
