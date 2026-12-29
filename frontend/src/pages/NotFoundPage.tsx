import type { CSSProperties } from 'react'
import { useLocation } from 'react-router'

import { useSession } from '../auth/session-context.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { primaryButtonClass } from '../components/styles.ts'
import { navItemsFor } from '../layouts/navigation.ts'
import { Link } from '../navigation/links.tsx'
import { nearestPage } from '../story/nearestPage.ts'

/** Every page there is, with the missing address lit next to the one it is closest to. */
export function NotFoundPage() {
  const { pathname } = useLocation()
  const pages = navItemsFor(useSession().user)
  const nearest = nearestPage(pathname, pages)
  const missingIndex = nearest ? pages.indexOf(nearest) + 1 : pages.length

  const missingRow = (
    <li key="missing" className="index-row index-missing">
      <span className="truncate font-mono" title={pathname}>
        {pathname}
      </span>
      <span className="index-note">Nothing on this line</span>
    </li>
  )
  const rows = pages.map((item) => (
    <li key={item.to} className="index-row">
      <Link to={item.to} className="index-link">
        {item.label}
      </Link>
      {item === nearest && <span className="index-note">Closest match</span>}
    </li>
  ))

  return (
    <>
      <PageHeader
        title="Page not found"
        description="The lamp read every line and this address isn’t one of them. These are all the pages."
        actions={
          <Link to="/" className={primaryButtonClass}>
            Go to dashboard
          </Link>
        }
      />

      <div className="index-frame">
        <ol
          aria-label="All pages"
          className="index-list"
          style={{ '--missing': missingIndex } as CSSProperties}
        >
          {rows.toSpliced(missingIndex, 0, missingRow)}
        </ol>
      </div>
    </>
  )
}
