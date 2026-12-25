import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  description?: string
  /** Shares this view transition name with the link that opens the page, so it is carried over. */
  titleTransition?: string
  /** Optional actions (buttons, links) shown next to the title. */
  actions?: ReactNode
}

export function PageHeader({ title, description, titleTransition, actions }: PageHeaderProps) {
  return (
    <header className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1
          style={{ viewTransitionName: titleTransition }}
          className="w-fit text-title font-semibold tracking-tight [overflow-wrap:anywhere]"
        >
          {title}
        </h1>
        {description !== undefined && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {actions !== undefined && <div className="flex shrink-0 gap-2">{actions}</div>}
    </header>
  )
}
