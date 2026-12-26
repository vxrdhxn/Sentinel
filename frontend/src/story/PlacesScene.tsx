import { useCentredChild } from '../motion/useCentredChild.ts'
import { SourceGlyph, type SourceName } from './SourceGlyph.tsx'

const PLACES: { glyph: SourceName; name: string; where: string; reads: string[] }[] = [
  {
    glyph: 'git',
    name: 'Git',
    where: 'Repositories on GitHub, GitLab, Bitbucket or any Git host',
    reads: ['The current files', 'The full history', 'Any branch'],
  },
  {
    glyph: 'kubernetes',
    name: 'Kubernetes',
    where: 'The namespaces you allow in a cluster',
    reads: ['ConfigMaps', 'Credentials typed into workloads', 'Leaky annotations', 'Stale Secrets'],
  },
  {
    glyph: 'aws',
    name: 'AWS',
    where: 'An account, through a read-only policy',
    reads: ['Old and unused access keys', 'Secrets that never rotate', 'Files in S3 buckets'],
  },
]

/** Where Sentinel looks. Scrolling moves the page under a lamp that stays still. */
export function PlacesScene() {
  const { listRef, centred } = useCentredChild<HTMLUListElement>()

  return (
    <section aria-labelledby="places-heading" className="pt-section">
      <h2 id="places-heading" className="px-gutter text-headline font-semibold tracking-tight">
        It reads the places secrets end up.
      </h2>
      <ul ref={listRef} className="mt-8 border-b border-control">
        {PLACES.map((place, index) => {
          const lit = centred === index
          return (
            <li
              key={place.name}
              className={`place @container border-t border-control px-gutter py-10 ${
                lit ? 'place-lit bg-lamp-room text-lamp-bright' : ''
              }`}
            >
              <div className="grid items-end gap-x-10 gap-y-4 @3xl:grid-cols-[minmax(0,5fr)_minmax(0,2fr)_minmax(0,4fr)]">
                <h3 className="font-display text-display font-semibold tracking-tight [font-variation-settings:'wdth'_88]">
                  {place.name}
                </h3>
                <svg viewBox="0 0 120 90" aria-hidden="true" className="place-glyph">
                  <SourceGlyph name={place.glyph} />
                </svg>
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
