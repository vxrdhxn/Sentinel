const RAYS = [0, 45, 90, 135, 180, 225, 270, 315]

/** Sentinel's mark: light leaving a lens. Its rays are drawn from the middle outwards. */
export function Burst({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className={className} fill="currentColor">
      {RAYS.map((turn, index) => (
        <rect
          key={turn}
          x="21.25"
          y={index % 2 === 0 ? 1 : 5}
          width="5.5"
          height={index % 2 === 0 ? 15 : 11}
          rx="1.2"
          transform={`rotate(${String(turn)} 24 24)`}
        />
      ))}
    </svg>
  )
}
