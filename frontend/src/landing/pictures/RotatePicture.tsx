import { Picture, Stroke } from './Picture.tsx'
import { turn } from './turn.ts'

const RECORD = ['Discovered', 'Confirmed', 'Remediated']

/** The old value struck out, the new one in its place, and the record of who did what. */
export function RotatePicture() {
  return (
    <Picture>
      <text x={20} y={70} className="picture-bright">
        DB_PASSWORD:
      </text>
      <text x={144} y={70}>
        plum-anchor-tide
      </text>
      <Stroke d="M140 65 H302" order={1} className="picture-stroke-bright" />
      <g className="picture-arrive" style={turn(3)}>
        <text x={20} y={112} className="picture-bright">
          DB_PASSWORD:
        </text>
        <text x={144} y={112} className="picture-bright">
          {'${DB_PASSWORD}'}
        </text>
      </g>
      <Stroke d="M28 196 H368" order={3} />
      {RECORD.map((entry, index) => (
        <g key={entry} className="picture-arrive" style={turn(index + 4)}>
          <circle cx={28 + index * 170} cy={196} r={7} className="picture-dot" />
          <text x={20 + index * 170} y={232} className="picture-bright">
            {entry}
          </text>
        </g>
      ))}
      <text x={20} y={312} className="picture-small picture-arrive" style={turn(7)}>
        Rotated. Not proven yet.
      </text>
    </Picture>
  )
}
