import type { ReactNode } from 'react'

import { turn } from './turn.ts'

/** The frame of every picture in the "how it works" story. The step beside it says the same. */
export function Picture({ children }: { children: ReactNode }) {
  return (
    <svg viewBox="0 0 480 360" aria-hidden="true" className="picture">
      {children}
    </svg>
  )
}

/** A stroke that is drawn from its start to its end. */
export function Stroke({
  d,
  order = 0,
  className = '',
}: {
  d: string
  order?: number
  className?: string
}) {
  return <path d={d} pathLength={1} className={`picture-stroke ${className}`} style={turn(order)} />
}

/** The lamp's two tubes across the picture. */
export function Tubes({ y, height }: { y: number; height: number }) {
  return (
    <>
      <rect x={0} y={y} width={480} height={3} className="picture-tube" />
      <rect x={0} y={y + height} width={480} height={3} className="picture-tube" />
    </>
  )
}
