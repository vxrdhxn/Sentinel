export type SourceName = 'git' | 'kubernetes' | 'aws'

/** A hexagon around a centre point: one node of a cluster. */
function hexagon(x: number, y: number, radius: number): string {
  const corners = Array.from({ length: 6 }, (_, corner) => {
    const angle = (Math.PI / 3) * corner + Math.PI / 6
    const across = x + radius * Math.cos(angle)
    const down = y + radius * Math.sin(angle)
    return `${across.toFixed(1)} ${down.toFixed(1)}`
  })
  return `M${corners.join(' L')} Z`
}

const NODES: [number, number][] = [
  [26, 30],
  [60, 30],
  [94, 30],
  [43, 59.4],
  [77, 59.4],
]

/**
 * A drawing of a source, 120 by 90, with one leak in it. The leak is the shape with the
 * class `glyph-leak`; styles decide whether it glows.
 */
export function SourceGlyph({ name }: { name: SourceName }) {
  if (name === 'git') {
    return (
      <g className="glyph">
        <path d="M8 62 H112 M26 62 C42 62 38 24 60 24 C82 24 78 62 94 62" />
        {[8, 26, 60, 94, 112].map((x) => (
          <circle key={x} cx={x} cy={62} r={5} className="glyph-solid" />
        ))}
        <circle cx={60} cy={24} r={8} className="glyph-leak" />
      </g>
    )
  }
  if (name === 'kubernetes') {
    return (
      <g className="glyph">
        {NODES.map(([x, y], index) => (
          <path key={index} d={hexagon(x, y, 17)} />
        ))}
        <path d={hexagon(77, 59.4, 9)} className="glyph-leak" />
      </g>
    )
  }
  return (
    <g className="glyph">
      <circle cx={30} cy={45} r={20} />
      <circle cx={30} cy={45} r={7} className="glyph-leak" />
      <path d="M50 45 H112 V60 M96 45 V56 M80 45 V60" />
    </g>
  )
}
