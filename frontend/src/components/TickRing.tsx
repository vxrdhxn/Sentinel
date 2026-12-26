/** A ring of short lines, like the edge of a dial. Only decoration. */
export function TickRing({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 200" aria-hidden="true" className={className} fill="none">
      <circle
        cx="100"
        cy="100"
        r="96"
        pathLength={360}
        stroke="currentColor"
        strokeWidth="5"
        strokeDasharray="0.7 2.3"
      />
    </svg>
  )
}
