import { SourceGlyph, type SourceName } from '../../story/SourceGlyph.tsx'
import { Picture, Stroke, Tubes } from './Picture.tsx'
import { turn } from './turn.ts'

const SOURCES: { name: SourceName; label: string; x: number }[] = [
  { name: 'git', label: 'Git', x: 20 },
  { name: 'kubernetes', label: 'Kubernetes', x: 180 },
  { name: 'aws', label: 'AWS', x: 340 },
]

/** Three kinds of source, wired to one lamp. */
export function ConnectPicture() {
  return (
    <Picture>
      {SOURCES.map((source, index) => (
        <g key={source.name} className="picture-arrive" style={turn(index)}>
          <svg x={source.x} y={20} width={120} height={90}>
            <SourceGlyph name={source.name} />
          </svg>
          <text x={source.x + 60} y={134} textAnchor="middle" className="picture-bright">
            {source.label}
          </text>
        </g>
      ))}
      <Stroke d="M80 150 V200 C80 226 240 206 240 252" order={3} />
      <Stroke d="M240 150 V252" order={3} />
      <Stroke d="M400 150 V200 C400 226 240 206 240 252" order={3} />
      <g className="picture-arrive" style={turn(5)}>
        <Tubes y={254} height={60} />
        <text x={240} y={291} textAnchor="middle" className="picture-bright">
          read only
        </text>
      </g>
    </Picture>
  )
}
