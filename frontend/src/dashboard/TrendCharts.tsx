import { useId, useState, type PointerEvent, type ReactNode } from 'react'

import { useFindingTrends } from '../api/queries.ts'
import type { FindingTrendDay } from '../api/types.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { formatDay, niceMax, TREND_RANGES, type TrendRange } from './trends.ts'

const PLOT_HEIGHT = 'h-36'

/** Index of the day under the pointer, from its horizontal position in the plot. */
function dayIndexAt(event: PointerEvent<HTMLElement>, count: number): number {
  const box = event.currentTarget.getBoundingClientRect()
  const fraction = box.width === 0 ? 0 : (event.clientX - box.left) / box.width
  return Math.min(count - 1, Math.max(0, Math.floor(fraction * count)))
}

function Tooltip({ day, leftPercent }: { day: FindingTrendDay; leftPercent: number }) {
  // Keep the tooltip inside the plot: anchor it left or right of the crosshair.
  const side =
    leftPercent > 60
      ? { right: `${String(100 - leftPercent)}%` }
      : { left: `${String(leftPercent)}%` }
  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute top-0 z-10 mx-2 min-w-36 rounded-md border border-border bg-surface p-2 text-xs shadow-md"
      style={side}
    >
      <p className="mb-1 font-medium">{formatDay(day.date)}</p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
        {(
          [
            ['Open', day.open],
            ['Opened', day.opened],
            ['Resolved', day.resolved],
            ['Reopened', day.reopened],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="contents">
            <dd className="text-right font-semibold tabular-nums">{value}</dd>
            <dt className="text-muted">{label}</dt>
          </div>
        ))}
      </dl>
    </div>
  )
}

interface PlotProps {
  days: FindingTrendDay[]
  label: string
  max: number
  children: ReactNode
}

/**
 * Shared frame for both charts: y-axis bounds, date labels and the hover layer. The
 * crosshair snaps to the day under the pointer and the tooltip lists every series.
 */
function Plot({ days, label, max, children }: PlotProps) {
  const [hovered, setHovered] = useState<number | null>(null)
  const hoveredDay = hovered === null ? undefined : days[hovered]
  const centerPercent = hovered === null ? 0 : ((hovered + 0.5) / days.length) * 100
  const first = days[0]
  const last = days.at(-1)

  return (
    <div className="grid grid-cols-[auto_1fr] gap-x-2 text-xs text-muted">
      <div className={`flex ${PLOT_HEIGHT} flex-col justify-between text-right tabular-nums`}>
        <span>{max}</span>
        <span>0</span>
      </div>
      <div
        role="img"
        aria-label={label}
        className={`relative ${PLOT_HEIGHT} border-b border-border`}
        onPointerMove={(event) => {
          setHovered(dayIndexAt(event, days.length))
        }}
        onPointerLeave={() => {
          setHovered(null)
        }}
      >
        <div aria-hidden="true" className="absolute inset-x-0 top-0 border-t border-border" />
        {hoveredDay !== undefined && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 w-px bg-muted"
            style={{ left: `${String(centerPercent)}%` }}
          />
        )}
        {children}
        {hoveredDay !== undefined && <Tooltip day={hoveredDay} leftPercent={centerPercent} />}
      </div>
      <span />
      <div className="mt-1 flex justify-between">
        <span>{first ? formatDay(first.date) : ''}</span>
        <span>{last ? formatDay(last.date) : ''}</span>
      </div>
    </div>
  )
}

function OpenLineChart({ days }: { days: FindingTrendDay[] }) {
  const max = niceMax(Math.max(...days.map((day) => day.open)))
  const x = (index: number) => ((index + 0.5) / days.length) * 100
  const y = (value: number) => 100 - (value / max) * 100
  const points = days.map((day, index) => `${String(x(index))},${String(y(day.open))}`)
  const last = days.at(-1)
  const area = `${String(x(0))},100 ${points.join(' ')} ${String(x(days.length - 1))},100`

  return (
    <Plot
      days={days}
      max={max}
      label={`Open findings per day, from ${String(days[0]?.open ?? 0)} to ${String(last?.open ?? 0)}`}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 h-full w-full overflow-visible"
      >
        <polygon points={area} className="fill-series-1 opacity-10" />
        <polyline
          points={points.join(' ')}
          fill="none"
          vectorEffect="non-scaling-stroke"
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
          className="stroke-series-1"
        />
      </svg>
      {last !== undefined && (
        // End dot and value as HTML, so the stretched SVG cannot distort them.
        <div
          aria-hidden="true"
          className="pointer-events-none absolute"
          style={{ left: `${String(x(days.length - 1))}%`, top: `${String(y(last.open))}%` }}
        >
          <span className="absolute -mt-1 -ml-1 block size-2 rounded-full bg-series-1 ring-2 ring-surface" />
          <span className="absolute -mt-5 -ml-8 w-7 text-right font-semibold text-fg tabular-nums">
            {last.open}
          </span>
        </div>
      )}
    </Plot>
  )
}

function FlowColumnChart({ days }: { days: FindingTrendDay[] }) {
  const max = niceMax(Math.max(...days.map((day) => Math.max(day.opened, day.resolved))))
  const height = (value: number) => `${String((value / max) * 100)}%`
  const opened = days.reduce((sum, day) => sum + day.opened, 0)
  const resolved = days.reduce((sum, day) => sum + day.resolved, 0)

  return (
    <Plot
      days={days}
      max={max}
      label={`Findings opened and resolved per day: ${String(opened)} opened, ${String(resolved)} resolved in total`}
    >
      <div aria-hidden="true" className="absolute inset-0 flex items-end">
        {days.map((day) => (
          <div
            key={day.date}
            className="flex h-full flex-1 items-end justify-center gap-[2px] px-[1px]"
          >
            {/* Columns grow from the baseline: square there, 4px rounded at the data end. */}
            <span
              className="w-full max-w-3 rounded-t-[4px] bg-series-1"
              style={{ height: height(day.opened) }}
            />
            <span
              className="w-full max-w-3 rounded-t-[4px] bg-series-2"
              style={{ height: height(day.resolved) }}
            />
          </div>
        ))}
      </div>
    </Plot>
  )
}

function LegendItem({ swatch, label }: { swatch: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden="true" className={`size-2.5 rounded-sm ${swatch}`} />
      {label}
    </span>
  )
}

function TrendTable({ days }: { days: FindingTrendDay[] }) {
  return (
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer text-accent hover:underline">Show as a table</summary>
      <div className="mt-2 max-h-64 overflow-auto rounded-md border border-border">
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

/** Finding trends (#146): open findings over time, and daily opened vs resolved. */
export function TrendCharts() {
  const [range, setRange] = useState<TrendRange>(30)
  const trends = useFindingTrends(range)
  const headingId = useId()

  return (
    <section aria-labelledby={headingId} className="rounded-lg border border-border bg-surface p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 id={headingId} className="text-sm font-semibold">
          Trends
        </h2>
        <div role="group" aria-label="Time range" className="flex gap-1">
          {TREND_RANGES.map((days) => (
            <button
              key={days}
              type="button"
              aria-pressed={range === days}
              onClick={() => {
                setRange(days)
              }}
              className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none ${
                range === days ? 'bg-accent text-accent-fg' : 'text-muted hover:bg-surface-muted'
              }`}
            >
              {days} days
            </button>
          ))}
        </div>
      </div>

      {trends.isPending ? (
        <LoadingState label="Loading trends…" />
      ) : trends.isError ? (
        <ErrorState
          title="Could not load trends"
          message={trends.error.message}
          onRetry={() => {
            void trends.refetch()
          }}
        />
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <h3 className="mb-2 text-xs font-medium text-muted">Open findings</h3>
              <OpenLineChart days={trends.data.days} />
            </div>
            <div>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                <h3 className="font-medium text-muted">Opened and resolved per day</h3>
                <div className="flex gap-3">
                  <LegendItem swatch="bg-series-1" label="Opened" />
                  <LegendItem swatch="bg-series-2" label="Resolved" />
                </div>
              </div>
              <FlowColumnChart days={trends.data.days} />
            </div>
          </div>
          <TrendTable days={trends.data.days} />
        </>
      )}
    </section>
  )
}
