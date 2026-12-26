import type { ChartBar } from './summary.ts'

/** What a part of a chart is called and how many findings it has: "Critical: 2 findings". */
export function BarCount({ bar }: { bar: ChartBar }) {
  return (
    <>
      <span className="truncate" title={bar.label}>
        {bar.label}
        <span className="sr-only">:</span>
      </span>{' '}
      <span className="text-right tabular-nums">
        {bar.value} <span className="sr-only">{bar.value === 1 ? 'finding' : 'findings'}</span>
      </span>
    </>
  )
}
