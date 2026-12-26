import { useEffect, useRef, useState, type RefObject } from 'react'

/** Only this thin band across the middle of the screen counts as the centre. */
const CENTRE_BAND = '-48% 0px -48% 0px'

/** The index of the list item that scrolling brought to the middle of the screen, or null. */
export function useCentredChild<List extends HTMLElement>(): {
  listRef: RefObject<List | null>
  centred: number | null
} {
  const listRef = useRef<List>(null)
  const [centred, setCentred] = useState<number | null>(null)

  useEffect(() => {
    const list = listRef.current
    if (!list || typeof IntersectionObserver === 'undefined') return
    const items = [...list.children]
    const observer = new IntersectionObserver(
      (entries) => {
        const entering = entries.find((entry) => entry.isIntersecting)
        if (entering) setCentred(items.indexOf(entering.target))
      },
      { rootMargin: CENTRE_BAND },
    )
    items.forEach((item) => {
      observer.observe(item)
    })
    return () => {
      observer.disconnect()
    }
  }, [])

  return { listRef, centred }
}
