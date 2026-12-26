import { useId, type ReactNode } from 'react'

interface PageSectionProps {
  title: string
  /** Shown at the right end of the heading. */
  action?: ReactNode
  children: ReactNode
}

/** A titled part of a page, on a card. */
export function PageSection({ title, action, children }: PageSectionProps) {
  const headingId = useId()
  return (
    <section
      aria-labelledby={headingId}
      className="page-card min-w-0 rounded-lg border border-border bg-surface p-5 text-sm"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id={headingId} className="text-lg font-semibold tracking-tight">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  )
}
