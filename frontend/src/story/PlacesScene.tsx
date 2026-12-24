import { useEffect, useRef, useState } from 'react'

const PLACES = [
  {
    name: 'Git',
    where: 'Repositories on GitHub, GitLab, Bitbucket or any Git host',
    reads: ['The current files', 'The full history', 'Any branch'],
  },
  {
    name: 'Kubernetes',
    where: 'The namespaces you allow in a cluster',
    reads: ['ConfigMaps', 'Credentials typed into workloads', 'Leaky annotations', 'Stale Secrets'],
  },
  {
    name: 'AWS',
    where: 'An account, through a read-only policy',
    reads: ['Old and unused access keys', 'Secrets that never rotate', 'Files in S3 buckets'],
  },
]

/** Only the thin band across the middle of the screen counts as being under the lamp. */
const LAMP_BAND = '-48% 0px -48% 0px'

/** The index of the row in the middle of the screen, or null. */
function useRowUnderLamp() {
  const listRef = useRef<HTMLUListElement>(null)
  const [litRow, setLitRow] = useState<number | null>(null)

  useEffect(() => {
    const list = listRef.current
    if (!list || typeof IntersectionObserver === 'undefined') return
    const rows = [...list.children]
    const observer = new IntersectionObserver(
      (entries) => {
        const entering = entries.find((entry) => entry.isIntersecting)
        if (entering) setLitRow(rows.indexOf(entering.target))
      },
      { rootMargin: LAMP_BAND },
    )
    rows.forEach((row) => {
      observer.observe(row)
    })
    return () => {
      observer.disconnect()
    }
  }, [])

  return { listRef, litRow }
}

/** Where Sentinel looks. Scrolling moves the page under a lamp that stays still. */
export function PlacesScene() {
  const { listRef, litRow } = useRowUnderLamp()

  return (
    <section aria-labelledby="places-heading" className="pt-section">
      <h2 id="places-heading" className="px-gutter text-title font-semibold tracking-tight">
        It reads the places secrets end up.
      </h2>
      <ul ref={listRef} className="mt-8 border-b border-control">
        {PLACES.map((place, index) => {
          const lit = litRow === index
          return (
            <li
              key={place.name}
              className={`place @container border-t border-control px-gutter py-10 ${
                lit ? 'place-lit bg-lamp-room text-lamp-bright' : ''
              }`}
            >
              <div className="grid items-end gap-x-10 gap-y-4 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
                <h3 className="font-display text-display font-semibold tracking-tight [font-variation-settings:'wdth'_88]">
                  {place.name}
                </h3>
                <div className="text-sm">
                  <p className={lit ? 'text-lamp-text' : 'text-muted'}>{place.where}</p>
                  <ul className="mt-2 space-y-1">
                    {place.reads.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
