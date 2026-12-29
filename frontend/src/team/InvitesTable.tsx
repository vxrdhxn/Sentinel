import { useRef, useState } from 'react'

import { useWithdrawInvite } from '../api/queries.ts'
import type { Invite } from '../api/types.ts'
import { ROLE_LABELS } from '../auth/session-context.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'
import { formatDate } from '../findings/format.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'

const COLUMNS = ['Invited', 'Role', 'Link works until']

interface InviteRowsProps {
  invite: Invite
  added: boolean
  confirming: boolean
  onConfirm: (confirming: boolean) => void
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

/** One invitation, and beneath it the question asked before withdrawing it. */
function InviteRows({ invite, added, confirming, onConfirm, onChanged }: InviteRowsProps) {
  const withdraw = useWithdrawInvite()
  const withdrawButton = useRef<HTMLButtonElement>(null)

  function withdrawInvite() {
    // The promise settles even when the refreshed list has already removed this row.
    void withdraw.mutateAsync(invite.id).then(
      () => {
        onChanged(`Withdrew the invitation for ${invite.email}.`)
      },
      () => undefined,
    )
  }

  return (
    <>
      <tr
        role="row"
        data-row={invite.id}
        data-added={added}
        data-open={confirming}
        className="ruled-row managed-row invite-row"
      >
        <th role="rowheader" scope="row" aria-label={invite.email} className="managed-name">
          {invite.email}
        </th>
        <td role="cell" className="invite-role">
          {ROLE_LABELS[invite.role]}
        </td>
        <td role="cell" className="invite-until">
          <span className="invite-until-label">Link works until </span>
          {formatDate(invite.expires_at)}
        </td>
        <td role="cell" className="managed-actions">
          <div>
            <button
              ref={withdrawButton}
              type="button"
              className="row-action"
              data-danger="true"
              aria-expanded={confirming}
              aria-label={`Withdraw the invitation for ${invite.email}`}
              onClick={() => {
                onConfirm(!confirming)
              }}
            >
              Withdraw
            </button>
          </div>
        </td>
      </tr>
      {confirming && (
        <tr role="row" data-row={`${invite.id} withdraw`} className="managed-panel">
          <td role="cell" colSpan={COLUMNS.length + 1} data-danger="true">
            <ConfirmDelete
              label={`Withdraw the invitation for ${invite.email}`}
              noun="invitation"
              action={{ idle: 'Withdraw', pending: 'Withdrawing…' }}
              pending={withdraw.isPending}
              error={withdraw.error}
              onDelete={withdrawInvite}
              onKeep={() => {
                onConfirm(false)
                withdrawButton.current?.focus()
              }}
            >
              Withdraw the invitation for <span className="font-medium">{invite.email}</span>? Its
              link stops working straight away.
            </ConfirmDelete>
          </td>
        </tr>
      )}
    </>
  )
}

interface InvitesTableProps {
  invites: Invite[]
  addedId: string | null
  onChanged: (message: string) => void
}

export function InvitesTable({ invites, addedId, onChanged }: InvitesTableProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  useRowMotion(bodyRef, `${invites.map((invite) => invite.id).join('\n')}\n${confirming ?? ''}`)

  return (
    <div className="ruled-frame">
      <table role="table" className="ruled-table">
        <caption className="sr-only">Open invitations</caption>
        <thead role="rowgroup">
          <tr role="row">
            {COLUMNS.map((column) => (
              <th key={column} role="columnheader" scope="col">
                {column}
              </th>
            ))}
            <th role="columnheader" scope="col">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody ref={bodyRef} role="rowgroup">
          {invites.map((invite) => (
            <InviteRows
              key={invite.id}
              invite={invite}
              added={invite.id === addedId}
              confirming={confirming === invite.id}
              onConfirm={(next) => {
                setConfirming(next ? invite.id : null)
              }}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
