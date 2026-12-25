import type { ReactNode } from 'react'

import { PageSection } from '../components/PageSection.tsx'
import { Link } from '../navigation/links.tsx'
import type { ChartBar } from './summary.ts'

interface BarChartProps {
  title: string
  bars: ChartBar[]
  footer?: ReactNode
}

/**
 * Horizontal bar chart in plain HTML. Every bar is a link to the matching findings list, so
 * the chart is usable by keyboard and screen reader, not only by pointer.
 */
export function BarChart({ title, bars, footer }: BarChartProps) {
  const max = Math.max(1, ...bars.map((bar) => bar.value))

  return (
    <PageSection title={title}>
      {bars.length === 0 ? (
        <p className="text-muted">No findings.</p>
      ) : (
        <ul>
          {bars.map((bar) => (
            <li key={bar.key}>
              <Link to={bar.to} className="bar-row">
                <span className="truncate" title={bar.label}>
                  {bar.label}
                  <span className="sr-only">:</span>
                </span>{' '}
                <span className="text-right tabular-nums">
                  {bar.value}{' '}
                  <span className="sr-only">{bar.value === 1 ? 'finding' : 'findings'}</span>
                </span>
                <span aria-hidden="true" className="bar-track">
                  {bar.value > 0 && (
                    <span
                      className="bar-fill"
                      data-closed={bar.closed}
                      style={{ width: `${String((bar.value / max) * 100)}%` }}
                    />
                  )}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {footer !== undefined && <div className="mt-3 text-xs text-muted">{footer}</div>}
    </PageSection>
  )
}
