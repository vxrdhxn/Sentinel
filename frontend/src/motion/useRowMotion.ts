import { useLayoutEffect, useRef, type RefObject } from 'react'

import { DURATION, EASING, STAGGER } from './tokens.ts'
import { useEffectsTier } from './effectsTier.ts'

/** Rows after this one arrive together, so a long list is never slow to appear. */
const MAX_STAGGERED_ROWS = 8

/**
 * Animates table rows when the list changes: rows that stay move from their old place to the
 * new one, and new rows fade in. Each row needs a `data-row` with a stable key. The first
 * list appears at once.
 */
export function useRowMotion(bodyRef: RefObject<HTMLTableSectionElement | null>, items: unknown) {
  const calm = useEffectsTier() === 'low'
  const places = useRef<Map<string, number> | null>(null)

  useLayoutEffect(() => {
    const rows = [...(bodyRef.current?.querySelectorAll<HTMLElement>('[data-row]') ?? [])]
    const before = places.current
    const after = new Map(rows.map((row) => [row.dataset.row ?? '', row.offsetTop]))
    places.current = after
    // jsdom has no Web Animations.
    if (before === null || calm || !('animate' in Element.prototype)) return

    let arrivals = 0
    for (const row of rows) {
      const key = row.dataset.row ?? ''
      const from = before.get(key)
      const to = after.get(key) ?? 0
      const timing = { duration: DURATION.base, easing: EASING.standard }
      if (from === undefined) {
        const delay = Math.min(arrivals, MAX_STAGGERED_ROWS) * STAGGER.rows
        arrivals += 1
        row.animate([{ opacity: 0 }, { opacity: 1 }], { ...timing, delay, fill: 'backwards' })
      } else if (from !== to) {
        row.animate(
          [{ transform: `translateY(${String(from - to)}px)` }, { transform: 'none' }],
          timing,
        )
      }
    }
  }, [bodyRef, calm, items])
}
