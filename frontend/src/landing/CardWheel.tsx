import type { CSSProperties, ReactNode } from 'react'

import { Burst } from '../components/Burst.tsx'
import { TickRing } from '../components/TickRing.tsx'

/** Made-up findings, and things Sentinel really shows. */
const CARDS: { caption: string; look: string; picture: ReactNode }[] = [
  {
    caption: 'Risk, out of 100',
    look: 'coral',
    picture: (
      <>
        <TickRing className="picture-ring" />
        <b>88</b>
      </>
    ),
  },
  {
    caption: 'A password in a file',
    look: 'night',
    picture: (
      <pre>
        {'environment:\n  DB_HOST: db\n  '}
        <mark>PASS: plum-tide</mark>
        {'\n  TTL: 300'}
      </pre>
    ),
  },
  {
    caption: 'From leak to proof',
    look: 'pale',
    picture: (
      <ol>
        <li>Found</li>
        <li>Confirmed</li>
        <li>Fixed</li>
        <li>Proven gone</li>
      </ol>
    ),
  },
  { caption: 'Three sources', look: 'purple', picture: <Burst className="picture-burst" /> },
  {
    caption: 'Status on a commit',
    look: 'night',
    picture: (
      <pre>
        {'sentinel/secrets\n\n'}
        <mark>failure</mark>
        {'\n1 open secret'}
      </pre>
    ),
  },
  {
    caption: 'A fingerprint, not a value',
    look: 'neon',
    picture: <b className="picture-mono">7c1e 04ab</b>,
  },
  {
    caption: 'Deadlines',
    look: 'pale',
    picture: (
      <span className="picture-bars">
        <i />
        <i />
        <i />
      </span>
    ),
  },
  {
    caption: 'Proven gone',
    look: 'night',
    picture: (
      <svg viewBox="0 0 24 24" className="picture-check">
        <path d="m4 12.5 5.5 5.5L20 6.5" />
      </svg>
    ),
  },
]

/** The cards twice around a circle, whose upper edge is all one sees. Only decoration. */
export function CardWheel() {
  return (
    <div aria-hidden="true" className="wheel">
      <div className="wheel-turn loop">
        {[...CARDS, ...CARDS].map((card, index) => (
          <div key={index} className="wheel-card" style={{ '--place': index } as CSSProperties}>
            <div className="picture" data-look={card.look}>
              {card.picture}
            </div>
            <p>{card.caption}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
