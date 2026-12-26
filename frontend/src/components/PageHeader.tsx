import type { ReactNode } from 'react'

import { PageBanner, type BackLink } from './PageBanner.tsx'

interface PageHeaderProps {
  title: string
  description?: string
  /**
   * Shares this view transition name with the link that opens the page, so it is carried over.
   */
  titleTransition?: string
  back?: BackLink
  /** Optional actions (buttons, links) shown next to the title. */
  actions?: ReactNode
}

export function PageHeader({
  title,
  description,
  titleTransition,
  back,
  actions,
}: PageHeaderProps) {
  return (
    <PageBanner back={back}>
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          <h1
            style={{ viewTransitionName: titleTransition }}
            className="w-fit text-title font-medium tracking-tight [overflow-wrap:anywhere]"
          >
            {title}
          </h1>
          {description !== undefined && (
            <p className="mt-1 max-w-prose text-sm [overflow-wrap:anywhere] text-muted">
              {description}
            </p>
          )}
        </div>
        {actions !== undefined && <div className="flex shrink-0 gap-2">{actions}</div>}
      </header>
    </PageBanner>
  )
}
