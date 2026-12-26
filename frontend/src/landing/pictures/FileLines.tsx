import { LINE_LENGTHS, lineAt } from './fileLayout.ts'

/** A file whose lines are too small to read, except the one with the credential. */
export function FileLines() {
  return LINE_LENGTHS.map((length, index) => (
    <g key={index}>
      <text x={34} y={lineAt(index) + 5} textAnchor="end" className="picture-small">
        {index + 2}
      </text>
      {length > 0 && (
        <rect
          x={index === 0 ? 56 : 76}
          y={lineAt(index) - 4}
          width={length}
          height={8}
          className="picture-bar"
        />
      )}
    </g>
  ))
}
