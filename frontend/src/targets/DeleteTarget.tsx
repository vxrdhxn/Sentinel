import { useDeleteTarget } from '../api/queries.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'

interface DeleteTargetProps {
  targetId: string
  onDeleted: () => void
  onKeep: () => void
}

/** Asks before deleting, and says what is lost and what is kept. */
export function DeleteTarget({ targetId, onDeleted, onKeep }: DeleteTargetProps) {
  const mutation = useDeleteTarget()
  return (
    <ConfirmDelete
      label={`Delete ${targetId}`}
      noun="target"
      pending={mutation.isPending}
      error={mutation.error}
      onKeep={onKeep}
      onDelete={() => {
        // The promise settles even when the refreshed list has already removed this row.
        void mutation.mutateAsync(targetId).then(onDeleted, () => undefined)
      }}
    >
      Delete <span className="font-medium">{targetId}</span>? Its scan history is removed. Its
      findings are kept, but no longer linked to a target.
    </ConfirmDelete>
  )
}
