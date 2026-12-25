import { useRef, useState } from 'react'

import { useDeletePolicy, useUpdatePolicy } from '../api/queries.ts'
import type { GovernancePolicy } from '../api/types.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'

interface PolicyActionsProps {
  policy: GovernancePolicy
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

export function PolicyActions({ policy, onChanged }: PolicyActionsProps) {
  const update = useUpdatePolicy()
  const remove = useDeletePolicy()
  const [confirming, setConfirming] = useState(false)
  const deleteButton = useRef<HTMLButtonElement>(null)

  // Both promises settle even when the refreshed report has already moved this policy away.
  function toggle() {
    const message = `${policy.enabled ? 'Disabled' : 'Enabled'} ${policy.name}.`
    void update.mutateAsync({ id: policy.id, body: { enabled: !policy.enabled } }).then(
      () => {
        onChanged(message)
      },
      () => undefined,
    )
  }

  function deletePolicy() {
    void remove.mutateAsync(policy.id).then(
      () => {
        onChanged(`Deleted ${policy.name}.`)
      },
      () => undefined,
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex gap-4">
        <button
          type="button"
          className="row-action"
          disabled={update.isPending}
          aria-label={`${policy.enabled ? 'Disable' : 'Enable'} ${policy.name}`}
          onClick={toggle}
        >
          {policy.enabled ? 'Disable' : 'Enable'}
        </button>
        <button
          ref={deleteButton}
          type="button"
          className="row-action"
          data-danger="true"
          aria-expanded={confirming}
          aria-label={`Delete ${policy.name}`}
          onClick={() => {
            setConfirming(!confirming)
          }}
        >
          Delete
        </button>
      </div>
      {update.error !== null && (
        <p role="alert" className="text-danger">
          {update.error.message}
        </p>
      )}
      {confirming && (
        <ConfirmDelete
          label={`Delete ${policy.name}`}
          noun="policy"
          pending={remove.isPending}
          error={remove.error}
          onDelete={deletePolicy}
          onKeep={() => {
            setConfirming(false)
            deleteButton.current?.focus()
          }}
        >
          Delete <span className="font-medium">{policy.name}</span>? Its findings are not changed.
          {policy.enabled && ' To stop checking it for now, disable it instead.'}
        </ConfirmDelete>
      )}
    </div>
  )
}
