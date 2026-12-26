import type { ReactNode } from 'react'

import { Burst } from './Burst.tsx'

interface EmptyStateProps {
  title: string
  description?: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="empty-state">
      <span aria-hidden="true" className="empty-state-mark">
        <Burst />
      </span>
      <h2 className="text-title font-medium tracking-tight">{title}</h2>
      {description !== undefined && <p className="mt-2 max-w-sm text-muted">{description}</p>}
      {action !== undefined && <div className="mt-6">{action}</div>}
    </div>
  )
}
