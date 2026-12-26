import { useState } from 'react'

import { useFindingTrends } from '../api/queries.ts'
import type { FindingTrendDay } from '../api/types.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { Plot } from './Plot.tsx'
import { formatDay, niceMax, TREND_RANGES, type TrendRange } from './trends.ts'

/** What a chart needs to mark the day being read and to report a new one. */
interface ReadingProps {
  day: number | null
  active: boolean
  onRead: (day: number | null) => void
}

function OpenLineChart({ days, ...reading }: { days: FindingTrendDay[] } & ReadingProps) {
  const max = niceMax(Math.max(...days.map((day) => day.open)))
  const x = (index: number) => ((index + 0.5) / days.length) * 100
  const y = (value: number) => 100 - (value / max) * 100
  const points = days.map((day, index) => `${String(x(index))},${String(y(day.open))}`)
  const area = `${String(x(0))},100 ${points.join(' ')} ${String(x(days.length - 1))},100`
  const last = days.at(-1)

  return (
    <Plot
      days={days}
      scale={[max, 0]}
      label={`Open findings per day, from ${String(days[0]?.open ?? 0)} to ${String(last?.open ?? 0)}`}
      {...reading}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 h-full w-full overflow-visible"
      >
        <polygon points={area} className="fill-fg opacity-10" />
        <polyline
          points={points.join(' ')}
          fill="none"
          vectorEffect="non-scaling-stroke"
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
          className="stroke-fg"
        />
      </svg>
      {last !== undefined && (
        // End dot and value as HTML, so the stretched SVG cannot distort them.
        <div
          aria-hidden="true"
          className="absolute"
          style={{ left: `${String(x(days.length - 1))}%`, top: `${String(y(last.open))}%` }}
        >
          <span className="absolute -mt-1 -ml-1 block size-2 rounded-full bg-fg ring-2 ring-bg" />
          <span className="absolute -mt-6 -ml-8 w-9 text-right text-sm font-semibold text-fg">
            {last.open}
          </span>
        </div>
      )}
      <div aria-hidden="true" className="plot-baseline bottom-0" />
    </Plot>
  )
}

/** Opened findings rise above the line and resolved ones hang below it, on one scale. */
function FlowChart({ days, ...reading }: { days: FindingTrendDay[] } & ReadingProps) {
  const max = niceMax(Math.max(...days.map((day) => Math.max(day.opened, day.resolved))))
  const height = (value: number) => `${String((value / max) * 100)}%`
  const opened = days.reduce((sum, day) => sum + day.opened, 0)
  const resolved = days.reduce((sum, day) => sum + day.resolved, 0)

  return (
    <Plot
      days={days}
      scale={[max, 0, max]}
      label={`Findings opened and resolved per day: ${String(opened)} opened, ${String(resolved)} resolved in total`}
      {...reading}
    >
      <div aria-hidden="true" className="absolute inset-0 flex">
        {days.map((day) => (
          <div key={day.date} className="flow-day">
            <div className="flow-half items-end">
              <span className="flow-opened" style={{ height: height(day.opened) }} />
            </div>
            <div className="flow-half items-start">
              <span className="flow-resolved" style={{ height: height(day.resolved) }} />
            </div>
          </div>
        ))}
      </div>
      <div aria-hidden="true" className="plot-baseline top-1/2" />
    </Plot>
  )
}

function LegendItem({ kind, label }: { kind: 'opened' | 'resolved'; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden="true" className={`flow-key flow-${kind}`} />
      {label}
    </span>
  )
}

function RangePicker({
  range,
  onChange,
}: {
  range: TrendRange
  onChange: (range: TrendRange) => void
}) {
  return (
    <div role="group" aria-label="Time range" className="flex">
      {TREND_RANGES.map((days) => (
        <button
          key={days}
          type="button"
          aria-pressed={range === days}
          onClick={() => {
            onChange(days)
          }}
          className="range-option"
        >
          {days} days
        </button>
      ))}
    </div>
  )
}

function TrendTable({ days }: { days: FindingTrendDay[] }) {
  return (
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer text-accent hover:underline">Show as a table</summary>
      <div className="mt-2 max-h-64 overflow-auto border border-border">
        <table className="min-w-full divide-y divide-border text-xs">
          <caption className="sr-only">Findings per day</caption>
          <thead className="sticky top-0 bg-surface-muted text-left text-muted">
            <tr>
              {['Date', 'Open', 'Opened', 'Resolved', 'Reopened'].map((heading) => (
                <th key={heading} scope="col" className="px-3 py-2 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border tabular-nums">
            {[...days].reverse().map((day) => (
              <tr key={day.date}>
                <th scope="row" className="px-3 py-1.5 text-left font-normal">
                  {formatDay(day.date)}
                </th>
                <td className="px-3 py-1.5">{day.open}</td>
                <td className="px-3 py-1.5">{day.opened}</td>
                <td className="px-3 py-1.5">{day.resolved}</td>
                <td className="px-3 py-1.5">{day.reopened}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

/** The day being read, and which chart it is read on. */
interface Reading {
  chart: 'open' | 'flow'
  day: number
}

/** Finding trends (#146): open findings over time, and daily opened vs resolved. */
export function TrendCharts() {
  const [range, setRange] = useState<TrendRange>(30)
  const [reading, setReading] = useState<Reading | null>(null)
  const trends = useFindingTrends(range)

  function readingOn(chart: Reading['chart']): ReadingProps {
    return {
      day: reading?.day ?? null,
      active: reading?.chart === chart,
      onRead: (day) => {
        setReading(day === null ? null : { chart, day })
      },
    }
  }

  return (
    <PageSection title="Trends" action={<RangePicker range={range} onChange={setRange} />}>
      {trends.isPending ? (
        <SheetLoading label="Loading trends…" />
      ) : trends.isError ? (
        <ErrorState
          title="Could not load trends"
          message={trends.error.message}
          onRetry={() => {
            void trends.refetch()
          }}
        />
      ) : (
        <div aria-busy={trends.isPlaceholderData}>
          {/* The charts of the last range stay readable while the next one loads. */}
          <div
            aria-hidden="true"
            className={`mb-4 h-0.5 text-fg ${trends.isPlaceholderData ? 'lamp-track' : ''}`}
          />
          <div className="grid gap-x-10 gap-y-8 lg:grid-cols-2">
            <div>
              <h3 className="mb-3 font-medium">Open findings</h3>
              <OpenLineChart days={trends.data.days} {...readingOn('open')} />
            </div>
            <div>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-medium">Opened and resolved per day</h3>
                <div className="flex gap-4 text-xs">
                  <LegendItem kind="opened" label="Opened" />
                  <LegendItem kind="resolved" label="Resolved" />
                </div>
              </div>
              <FlowChart days={trends.data.days} {...readingOn('flow')} />
            </div>
          </div>
          <TrendTable days={trends.data.days} />
        </div>
      )}
    </PageSection>
  )
}
