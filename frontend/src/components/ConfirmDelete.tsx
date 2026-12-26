import type { ReactNode } from 'react'

import type { ApiError } from '../api/errors.ts'
import { Button } from './Button.tsx'

const DELETE = { idle: 'Delete', pending: 'Deleting…' }

interface ConfirmDeleteProps {
  /** Names the dialog, e.g. "Delete payments-service". */
  label: string
  /** What is lost, and what is kept. */
  children: ReactNode
  /** What is deleted, in one word, e.g. "target". */
  noun: string
  /** What the button says, when the thing is not simply deleted. */
  action?: { idle: string; pending: string }
  pending: boolean
  error: ApiError | null
  onDelete: () => void
  onKeep: () => void
}

/** Asks before something is deleted for good, next to the thing itself. */
export function ConfirmDelete({
  label,
  children,
  noun,
  action = DELETE,
  pending,
  error,
  onDelete,
  onKeep,
}: ConfirmDeleteProps) {
  return (
    <div role="alertdialog" aria-label={label} className="space-y-3 text-sm">
      <p className="max-w-prose [overflow-wrap:anywhere]">{children}</p>
      {error !== null && (
        <p role="alert" className="text-danger">
          {error.message}
        </p>
      )}
      <div className="flex gap-2">
        <Button variant="danger" loading={pending} onClick={onDelete}>
          {pending ? action.pending : `${action.idle} ${noun}`}
        </Button>
        {/* Focus starts on the choice that changes nothing. */}
        <Button autoFocus onClick={onKeep}>
          Keep {noun}
        </Button>
      </div>
    </div>
  )
}
