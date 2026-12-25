import { useDeleteTarget } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'

interface DeleteTargetProps {
  targetId: string
  onDeleted: () => void
  onKeep: () => void
}

/** Asks before deleting, and says what is lost and what is kept. */
export function DeleteTarget({ targetId, onDeleted, onKeep }: DeleteTargetProps) {
  const mutation = useDeleteTarget()
  return (
    <div role="alertdialog" aria-label={`Delete ${targetId}`} className="space-y-3">
      <p className="max-w-prose [overflow-wrap:anywhere]">
        Delete <span className="font-medium">{targetId}</span>? Its scan history is removed. Its
        findings are kept, but no longer linked to a target.
      </p>
      {mutation.error !== null && (
        <p role="alert" className="text-danger">
          {mutation.error.message}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          variant="danger"
          loading={mutation.isPending}
          onClick={() => {
            mutation.mutate(targetId, { onSuccess: onDeleted })
          }}
        >
          {mutation.isPending ? 'Deleting…' : 'Delete target'}
        </Button>
        {/* Focus starts on the choice that changes nothing. */}
        <Button autoFocus onClick={onKeep}>
          Keep target
        </Button>
      </div>
    </div>
  )
}
