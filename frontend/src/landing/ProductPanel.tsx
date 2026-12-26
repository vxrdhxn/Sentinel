import type { CSSProperties } from 'react'

const FIGURES = [
  { label: 'Open', value: '12' },
  { label: 'Critical', value: '1' },
  { label: 'High', value: '4' },
  { label: 'Proven gone', value: '38' },
]

const URGENT = [
  { type: 'Database credential', place: 'payments', risk: 88 },
  { type: 'Cloud credential', place: 'infrastructure', risk: 72 },
  { type: 'API key', place: 'checkout', risk: 61 },
]

/** Findings by type, as shares of the ring. Each one starts where the last one ends. */
const RING = [
  { start: 0, share: 42, colour: 'var(--app-glow)' },
  { start: 42, share: 27, colour: '#ffb199' },
  { start: 69, share: 19, colour: '#8f9bff' },
  { start: 88, share: 12, colour: '#4a43c9' },
]

const OPEN_LINE =
  'M0 62 L22 58 L44 60 L66 47 L88 50 L110 36 L132 40 L154 28 L176 33 L198 22 L220 27 L242 18 L264 24 L286 14 L308 20 L330 26 L352 38 L374 44 L400 52'
const FIXED_LINE =
  'M0 76 L40 74 L80 70 L120 71 L160 60 L200 56 L240 47 L280 42 L320 30 L360 20 L400 12'
const NEW_LINE =
  'M0 60 L40 66 L80 58 L120 64 L160 52 L200 58 L240 62 L280 55 L320 66 L360 62 L400 70'

/** How far a layer floats above the panel before the page is scrolled. */
function lift(height: number): CSSProperties {
  return { '--lift': height } as CSSProperties
}

function Tabs({ options, chosen }: { options: string[]; chosen: string }) {
  return (
    <span className="product-tabs">
      {options.map((option) => (
        <span key={option} data-chosen={option === chosen}>
          {option}
        </span>
      ))}
    </span>
  )
}

/**
 * A drawing of the dashboard with made-up findings, in layers that can float apart. It is
 * only decoration: the text beside it says what matters.
 */
export function ProductPanel({ floating = false }: { floating?: boolean }) {
  return (
    <div aria-hidden="true" className="product" data-floating={floating}>
      <div className="product-board">
        <div className="product-side">
          {Array.from({ length: 8 }, (_, index) => (
            <span key={index} data-chosen={index === 0} />
          ))}
        </div>
        <div className="product-top">
          {FIGURES.map((figure) => (
            <span key={figure.label}>
              <small>{figure.label}</small>
              {figure.value}
            </span>
          ))}
          <em>Example data</em>
        </div>

        <div className="product-card product-open" style={lift(1)}>
          <header>
            Open findings
            <Tabs options={['Week', 'Month', 'Quarter']} chosen="Month" />
          </header>
          <svg viewBox="0 0 400 84" preserveAspectRatio="none">
            <path d={`${OPEN_LINE} V84 H0 Z`} className="product-area" />
            <path d={OPEN_LINE} className="product-line-open" />
          </svg>
        </div>

        <div className="product-card product-flow" style={lift(2)}>
          <header>
            Found and fixed
            <Tabs options={['All', 'Git', 'Kubernetes', 'AWS']} chosen="All" />
          </header>
          <svg viewBox="0 0 400 84" preserveAspectRatio="none">
            <path d="M0 21 H400 M0 42 H400 M0 63 H400" className="product-grid" />
            <path d={NEW_LINE} className="product-line-new" />
            <path d={FIXED_LINE} className="product-line-fixed" />
          </svg>
        </div>

        <div className="product-card product-urgent" style={lift(1.6)}>
          <header>Fix first</header>
          <ul>
            {URGENT.map((finding) => (
              <li key={finding.place}>
                <span>
                  {finding.type}
                  <small>{finding.place}</small>
                </span>
                <b data-high={finding.risk >= 75}>{finding.risk}</b>
              </li>
            ))}
          </ul>
        </div>

        <div className="product-card product-types" style={lift(2.4)}>
          <header>By type</header>
          <svg viewBox="0 0 100 100">
            {RING.map((part) => (
              <circle
                key={part.colour}
                cx="50"
                cy="50"
                r="38"
                pathLength={100}
                stroke={part.colour}
                strokeDasharray={`${String(part.share - 1.5)} 100`}
                strokeDashoffset={-part.start}
              />
            ))}
            <text x="50" y="49">
              12
            </text>
            <text x="50" y="62" className="product-note">
              open
            </text>
          </svg>
        </div>
      </div>
    </div>
  )
}
