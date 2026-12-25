import { useLayoutEffect, useRef, type RefObject } from 'react'

import { DURATION, EASING, STAGGER } from './tokens.ts'
import { useEffectsTier } from './effectsTier.ts'

/** Rows after this one arrive together, so a long list is never slow to appear. */
const MAX_STAGGERED_ROWS = 8

/** Where each row starts, by its key. */
function rowPlaces(rows: HTMLElement[]): Map<string, number> {
  return new Map(rows.map((row) => [row.dataset.row ?? '', row.offsetTop]))
}

function rowsIn(body: HTMLElement | null): HTMLElement[] {
  return [...(body?.querySelectorAll<HTMLElement>('[data-row]') ?? [])]
}

/**
 * Animates table rows when the list changes: rows that stay move from their old place to the
 * new one, and new rows fade in. Each row needs a `data-row` with a stable key. The first
 * list appears at once.
 */
export function useRowMotion(bodyRef: RefObject<HTMLTableSectionElement | null>, items: unknown) {
  const calm = useEffectsTier() === 'low'
  const places = useRef<Map<string, number> | null>(null)

  useLayoutEffect(() => {
    const rows = rowsIn(bodyRef.current)
    const before = places.current
    const after = rowPlaces(rows)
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

  // Rows also change height on their own, as text wraps or a form grows. Remembering the new
  // places keeps the next move from starting at an old one.
  useLayoutEffect(() => {
    const body = bodyRef.current
    // jsdom has no ResizeObserver.
    if (body === null || !('ResizeObserver' in window)) return
    const observer = new ResizeObserver(() => {
      places.current = rowPlaces(rowsIn(body))
    })
    observer.observe(body)
    return () => {
      observer.disconnect()
    }
  }, [bodyRef])
}
