import { LEAK_LINE, lineAt } from './fileLayout.ts'
import { FileLines } from './FileLines.tsx'
import { Picture, Stroke, Tubes } from './Picture.tsx'
import { turn } from './turn.ts'

/** The same file under the same lamp. Nothing glows, and the thread is woven in. */
export function SecondPassPicture() {
  const line = lineAt(LEAK_LINE)
  return (
    <Picture>
      <FileLines />
      <text x={76} y={line + 5} className="picture-bright">
        DB_PASSWORD:
      </text>
      <text x={200} y={line + 5} className="picture-bright">
        {'${DB_PASSWORD}'}
      </text>
      <g className="picture-lamp">
        <Tubes y={line - 24} height={46} />
      </g>
      <Stroke d={`M76 ${String(line + 14)} H334`} order={4} className="picture-stroke-verified" />
      <text x={350} y={line + 5} className="picture-verified picture-arrive" style={turn(5)}>
        Proven gone
      </text>
    </Picture>
  )
}
