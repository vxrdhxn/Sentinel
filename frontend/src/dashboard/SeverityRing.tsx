import { PageSection } from '../components/PageSection.tsx'
import { Link } from '../navigation/links.tsx'
import { BarCount } from './BarCount.tsx'
import { Ring } from './Ring.tsx'
import type { ChartBar } from './summary.ts'

/** Findings by severity as a ring. The list below it says the same in words, with links. */
export function SeverityRing({ bars }: { bars: ChartBar[] }) {
  return (
    <PageSection title="Findings by severity">
      <div className="severity-ring">
        <Ring parts={bars} note="in total" />
        <ul className="ring-list">
          {bars.map((bar) => (
            <li key={bar.key}>
              <Link to={bar.to} data-severity={bar.key} className="ring-row">
                <span aria-hidden="true" className="swatch" />
                <BarCount bar={bar} />
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </PageSection>
  )
}
