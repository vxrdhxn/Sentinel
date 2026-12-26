import type { ReactNode } from 'react'

import { Link } from '../navigation/links.tsx'

export interface BackLink {
  to: string
  label: string
}

interface PageBannerProps {
  /** The list a detail page was opened from. */
  back?: BackLink | undefined
  children?: ReactNode
}

/** The top of every page in the app: its name, and the way back. */
export function PageBanner({ back, children }: PageBannerProps) {
  return (
    <div className="page-banner">
      {back !== undefined && (
        <nav aria-label="Breadcrumb" className="mb-3 text-sm">
          <Link to={back.to} className="text-accent-ink">
            ← {back.label}
          </Link>
        </nav>
      )}
      {children}
    </div>
  )
}
