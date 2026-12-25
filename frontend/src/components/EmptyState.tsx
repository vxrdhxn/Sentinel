import type { ReactNode } from 'react'

interface EmptyStateProps {
  title: string
  description?: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center rounded-lg border border-dashed border-control px-6 py-12 text-center">
      <h2 className="text-base font-medium">{title}</h2>
      {description !== undefined && (
        <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>
      )}
      {action !== undefined && <div className="mt-4">{action}</div>}
    </div>
  )
}
