import type { PointerEvent, ReactNode } from 'react'

import type { FindingTrendDay } from '../api/types.ts'
import { formatDay } from './trends.ts'

/** Index of the day under the pointer, from its horizontal position in the plot. */
function dayIndexAt(event: PointerEvent<HTMLElement>, count: number): number {
  const box = event.currentTarget.getBoundingClientRect()
  const fraction = box.width === 0 ? 0 : (event.clientX - box.left) / box.width
  return Math.min(count - 1, Math.max(0, Math.floor(fraction * count)))
}

function dayValues(day: FindingTrendDay): [label: string, value: number][] {
  return [
    ['Open', day.open],
    ['Opened', day.opened],
    ['Resolved', day.resolved],
    ['Reopened', day.reopened],
  ]
}

function Tooltip({ day, leftPercent }: { day: FindingTrendDay; leftPercent: number }) {
  // Keep the tooltip inside the plot: anchor it left or right of the crosshair.
  const side =
    leftPercent > 50
      ? { right: `${String(100 - leftPercent)}%` }
      : { left: `${String(leftPercent)}%` }
  return (
    <div role="tooltip" className="plot-tooltip" style={side}>
      <p className="mb-1 font-medium">{formatDay(day.date)}</p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
        {dayValues(day).map(([label, value]) => (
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
  /** What the chart shows, for screen readers. */
  label: string
  /** Values beside the plot, from top to bottom. */
  scale: number[]
  /** The day being read on either chart, marked on both. */
  day: number | null
  /** This chart is the one being read, so it carries the tooltip. */
  active: boolean
  onRead: (day: number | null) => void
  children: ReactNode
}

/**
 * Shared frame for the trend charts: scale, dates, and reading one day at a time with a
 * pointer, a finger, or the arrow keys.
 */
export function Plot({ days, label, scale, day, active, onRead, children }: PlotProps) {
  const readDay = day === null ? undefined : days[day]
  const centerPercent = day === null ? 0 : ((day + 0.5) / days.length) * 100
  const keyboardDay = day ?? days.length - 1
  const described = days[keyboardDay]
  const first = days[0]
  const last = days.at(-1)

  return (
    <div className="plot">
      <div className="plot-scale">
        {scale.map((value, index) => (
          <span key={index}>{value}</span>
        ))}
      </div>
      <div
        className="plot-area"
        onPointerMove={(event) => {
          onRead(dayIndexAt(event, days.length))
        }}
        onPointerLeave={() => {
          onRead(null)
        }}
      >
        <div role="img" aria-label={label} className="absolute inset-0">
          {children}
        </div>
        {readDay !== undefined && (
          <div
            aria-hidden="true"
            className="plot-crosshair"
            style={{ left: `${String(centerPercent)}%` }}
          />
        )}
        <input
          type="range"
          className="plot-reader"
          aria-label={`Day to read: ${label}`}
          aria-valuetext={
            described &&
            `${formatDay(described.date)}: ${dayValues(described)
              .map(([name, value]) => `${name} ${String(value)}`)
              .join(', ')}`
          }
          min={0}
          max={days.length - 1}
          value={keyboardDay}
          onFocus={() => {
            onRead(keyboardDay)
          }}
          onBlur={() => {
            onRead(null)
          }}
          onChange={(event) => {
            onRead(event.target.valueAsNumber)
          }}
        />
        {active && readDay !== undefined && <Tooltip day={readDay} leftPercent={centerPercent} />}
      </div>
      <div className="plot-dates">
        <span>{first ? formatDay(first.date) : ''}</span>
        <span>{last ? formatDay(last.date) : ''}</span>
      </div>
    </div>
  )
}
