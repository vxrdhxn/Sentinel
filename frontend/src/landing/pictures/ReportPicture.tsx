import { Picture, Stroke } from './Picture.tsx'
import { turn } from './turn.ts'

const MESSAGES = [
  { to: 'Commit status', title: 'sentinel/secrets: failure', detail: '1 open secret of high…' },
  { to: 'Webhook', title: 'scan.completed', detail: 'finding_count: 1' },
  { to: 'CI job', title: 'exit 1', detail: '1 open finding at or above high' },
]

/** One result, sent to the places people already look. */
export function ReportPicture() {
  return (
    <Picture>
      <circle cx={26} cy={180} r={11} className="picture-glow" />
      {MESSAGES.map((message, index) => {
        const y = 66 + index * 114
        return (
          <g key={message.to}>
            <Stroke d={`M40 180 C90 180 70 ${String(y)} 124 ${String(y)}`} order={index} />
            <g className="picture-arrive" style={turn(index + 2)}>
              <rect x={124} y={y - 46} width={340} height={92} className="picture-card" />
              <text x={142} y={y - 20} className="picture-small">
                {message.to}
              </text>
              <text x={142} y={y + 5} className="picture-bright">
                {message.title}
              </text>
              <text x={142} y={y + 28} className="picture-small">
                {message.detail}
              </text>
            </g>
          </g>
        )
      })}
    </Picture>
  )
}
