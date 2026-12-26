import { Picture, Stroke } from './Picture.tsx'
import { turn } from './turn.ts'

const COMMITS = [40, 130, 220, 310, 400]
const LEAKED_IN = 130

/** The commit that let it in, and the other places the same secret turned up. */
export function ContextPicture() {
  return (
    <Picture>
      <Stroke d="M20 96 H460" />
      {COMMITS.map((x, index) => (
        <circle
          key={x}
          cx={x}
          cy={96}
          r={x === LEAKED_IN ? 11 : 6}
          className={`picture-arrive ${x === LEAKED_IN ? 'picture-glow' : 'picture-dot'}`}
          style={turn(index)}
        />
      ))}
      <g className="picture-arrive" style={turn(3)}>
        <text x={LEAKED_IN} y={46} textAnchor="middle" className="picture-bright">
          added here
        </text>
        <text x={LEAKED_IN} y={66} textAnchor="middle" className="picture-small">
          14 months ago
        </text>
      </g>
      <g className="picture-arrive" style={turn(4)}>
        <text x={400} y={46} textAnchor="middle" className="picture-bright">
          today
        </text>
        <text x={400} y={66} textAnchor="middle" className="picture-small">
          still in the code
        </text>
      </g>
      <Stroke d="M130 110 V222 H176" order={4} className="picture-stroke-glow" />
      <Stroke d="M130 110 V290 H176" order={5} className="picture-stroke-glow" />
      <g className="picture-arrive" style={turn(6)}>
        <text x={188} y={172} className="picture-small">
          The same secret, elsewhere
        </text>
        <text x={188} y={227} className="picture-bright">
          refund-desk
        </text>
        <text x={188} y={295} className="picture-bright">
          production cluster
        </text>
      </g>
    </Picture>
  )
}
