import { LEAK_LINE, lineAt } from './fileLayout.ts'
import { FileLines } from './FileLines.tsx'
import { Picture, Tubes } from './Picture.tsx'
import { turn } from './turn.ts'

/** The lamp goes down the file and stops on the line that glows. */
export function FirstPassPicture() {
  const line = lineAt(LEAK_LINE)
  return (
    <Picture>
      <FileLines />
      <text x={76} y={line + 5} className="picture-bright">
        DB_PASSWORD:
      </text>
      <text x={200} y={line + 5} className="picture-glow picture-arrive" style={turn(3)}>
        plum-anchor-tide
      </text>
      <g className="picture-lamp">
        <Tubes y={line - 24} height={46} />
      </g>
    </Picture>
  )
}
