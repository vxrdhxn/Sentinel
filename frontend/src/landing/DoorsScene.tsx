import type { ReactNode } from 'react'

const RODS = Array.from({ length: 22 }, (_, index) => index)

/** What Sentinel knows about one made-up finding, as loose labels. */
const LABELS = [
  { name: 'Risk', value: '88', tone: 'coral', x: 4, y: 12, turn: -24 },
  { name: 'Status', value: 'Confirmed', tone: 'green', x: 50, y: 10, turn: 14 },
  { name: 'Type', value: 'Database credential', tone: 'rose', x: -4, y: 33, turn: -16 },
  { name: 'Owner', value: 'payments', tone: 'violet', x: 48, y: 31, turn: 10 },
  { name: 'File', value: 'compose.yml', tone: 'indigo', x: 4, y: 54, turn: 5 },
  { name: 'Source', value: 'Git', tone: 'blue', x: 64, y: 52, turn: -9 },
  { name: 'Commit', value: '7c1e04a', tone: 'lilac', x: 34, y: 70, turn: -13 },
  { name: 'Found', value: 'Today', tone: 'coral', x: 6, y: 86, turn: 3 },
] as const

function Door({
  title,
  href,
  picture,
  lead,
  children,
}: {
  title: string
  href: string
  picture: ReactNode
  lead: string
  children: string
}) {
  return (
    <li>
      <a href={href} className="door group">
        <h3 className="mb-3 font-medium">{title}</h3>
        <span aria-hidden="true" className="door-picture">
          {picture}
          <span className="door-plus">+</span>
        </span>
        <p className="mt-4 text-muted">
          <strong className="font-medium text-fg">{lead}</strong> {children}
        </p>
      </a>
    </li>
  )
}

/** Two ways further into the page. */
export function DoorsScene() {
  return (
    <section
      data-theme="electric"
      aria-label="Sources and findings"
      className="bg-bg px-gutter pb-section text-fg"
    >
      <ul className="mx-auto grid max-w-5xl gap-x-5 gap-y-14 md:grid-cols-2">
        <Door
          title="Sources"
          href="#sources"
          lead="Git repositories, Kubernetes clusters and AWS accounts,"
          picture={
            <span className="rods">
              {RODS.map((rod) => (
                <span key={rod} style={{ height: `${String(94 - rod * 2.6)}%` }} />
              ))}
            </span>
          }
        >
          with the whole history included. Sentinel only reads what it scans.
        </Door>
        <Door
          title="Findings"
          href="#how-it-works"
          lead="Every leak becomes a finding with a risk, an owner and a history,"
          picture={LABELS.map((label) => (
            <span
              key={label.name}
              className="door-label"
              data-tone={label.tone}
              style={{
                left: `${String(label.x)}%`,
                top: `${String(label.y)}%`,
                rotate: `${String(label.turn)}deg`,
              }}
            >
              <small>{label.name}</small>
              {label.value}
            </span>
          ))}
        >
          followed until a later scan proves it gone.
        </Door>
      </ul>
    </section>
  )
}
