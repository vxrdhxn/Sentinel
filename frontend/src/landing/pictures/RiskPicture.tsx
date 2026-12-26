import {
  CERTAIN_POINTS,
  EXPOSURE_POINTS,
  HIGH_IMPACT_POINTS,
  TYPE_POINTS,
} from '../../story/riskModel.ts'
import { Picture } from './Picture.tsx'
import { turn } from './turn.ts'

const SHARES = [
  { label: 'Database password', points: TYPE_POINTS.database_credential },
  { label: 'Public repository', points: EXPOSURE_POINTS.public },
  { label: 'Certain match', points: CERTAIN_POINTS },
  { label: 'Used in deployment', points: HIGH_IMPACT_POINTS },
]
const SCORE = SHARES.reduce((sum, share) => sum + share.points, 0)
const WIDTH_PER_POINT = 5

/** The score, added up from its reasons, and whose finding it is. */
export function RiskPicture() {
  return (
    <Picture>
      <text x={20} y={112} className="picture-score picture-glow">
        {SCORE}
      </text>
      <text x={184} y={70} className="picture-bright">
        Critical
      </text>
      <text x={184} y={94} className="picture-small">
        out of 100
      </text>
      {SHARES.map((share, index) => (
        <g key={share.label}>
          <text x={20} y={164 + index * 34} className="picture-small">
            {share.label}
          </text>
          <rect
            x={220}
            y={154 + index * 34}
            width={share.points * WIDTH_PER_POINT}
            height={10}
            className="picture-grow picture-tube"
            style={turn(index)}
          />
          <text
            x={232 + share.points * WIDTH_PER_POINT}
            y={164 + index * 34}
            className="picture-bright"
          >
            {share.points}
          </text>
        </g>
      ))}
      <g className="picture-arrive" style={turn(5)}>
        <rect x={20} y={296} width={440} height={1} className="picture-tube" />
        <text x={20} y={330} className="picture-small">
          CODEOWNERS
        </text>
        <text x={220} y={330} className="picture-bright">
          payments team
        </text>
      </g>
    </Picture>
  )
}
