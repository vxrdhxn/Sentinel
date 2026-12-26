/** Empty space between two parts, out of 100 for the whole ring. */
const GAP = 1.5

interface RingProps {
  /** Named after a severity, which gives a part its colour. */
  parts: readonly { key: string; value: number }[]
  /** Under the total in the middle. */
  note: string
}

/** Shares of a whole as a ring. Only a picture: whatever shows it lists the numbers too. */
export function Ring({ parts, note }: RingProps) {
  const total = parts.reduce((sum, part) => sum + part.value, 0)
  const present = parts.filter((part) => part.value > 0)
  const gap = present.length > 1 ? GAP : 0

  return (
    <svg viewBox="0 0 100 100" aria-hidden="true">
      <g transform="rotate(-90 50 50)">
        {present.map((part, index) => {
          const before = present.slice(0, index).reduce((sum, other) => sum + other.value, 0)
          const share = (part.value / total) * 100
          return (
            <circle
              key={part.key}
              cx="50"
              cy="50"
              r="42"
              pathLength={100}
              data-severity={part.key}
              className="ring-part"
              strokeDasharray={`${String(Math.max(0.5, share - gap))} 100`}
              strokeDashoffset={(-before / total) * 100}
            />
          )
        })}
      </g>
      <text x="50" y="52" className="ring-total">
        {total}
      </text>
      <text x="50" y="64" className="ring-note">
        {note}
      </text>
    </svg>
  )
}
