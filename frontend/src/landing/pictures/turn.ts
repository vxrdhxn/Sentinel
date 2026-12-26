import type { CSSProperties } from 'react'

/** Its turn in the picture: parts with a higher number appear later. */
export function turn(order: number): CSSProperties {
  return { '--turn': order } as CSSProperties
}
