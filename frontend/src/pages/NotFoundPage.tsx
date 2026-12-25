import type { CSSProperties } from 'react'
import { useLocation } from 'react-router'

import { primaryButtonClass } from '../components/styles.ts'
import { NAV_ITEMS } from '../layouts/navigation.ts'
import { Link } from '../navigation/links.tsx'
import { nearestPage } from '../story/nearestPage.ts'

/** Every page there is, with the missing address lit next to the one it is closest to. */
export function NotFoundPage() {
  const { pathname } = useLocation()
  const nearest = nearestPage(pathname, NAV_ITEMS)
  const missingIndex = nearest ? NAV_ITEMS.indexOf(nearest) + 1 : NAV_ITEMS.length

  const missingRow = (
    <li key="missing" className="index-row index-missing">
      <span className="truncate font-mono" title={pathname}>
        {pathname}
      </span>
      <span className="index-note">Nothing on this line</span>
    </li>
  )
  const rows = NAV_ITEMS.map((item) => (
    <li key={item.to} className="index-row">
      <Link to={item.to} className="index-link">
        {item.label}
      </Link>
      {item === nearest && <span className="index-note">Closest match</span>}
    </li>
  ))

  return (
    <div className="max-w-5xl">
      <h1 className="text-headline font-semibold tracking-tight">Page not found</h1>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-prose text-muted">
          The lamp read every line and this address isn’t one of them. These are all the pages.
        </p>
        <Link to="/" className={primaryButtonClass}>
          Go to dashboard
        </Link>
      </div>

      <div className="index-frame mt-8">
        <ol
          aria-label="All pages"
          className="index-list"
          style={{ '--missing': missingIndex } as CSSProperties}
        >
          {rows.toSpliced(missingIndex, 0, missingRow)}
        </ol>
      </div>
    </div>
  )
}
