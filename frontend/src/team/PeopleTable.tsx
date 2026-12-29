import { useRef, useState } from 'react'

import { useChangeRole, useRemoveTeammate } from '../api/queries.ts'
import type { Role, User } from '../api/types.ts'
import { standing } from '../auth/account.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'
import { selectClass } from '../components/styles.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { ROLE_OPTIONS } from './roles.ts'

const COLUMNS = ['Person', 'Role']

interface PersonRowsProps {
  person: User
  confirming: boolean
  onConfirm: (confirming: boolean) => void
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

/** One person, and beneath them the question asked before removing them. */
function PersonRows({ person, confirming, onConfirm, onChanged }: PersonRowsProps) {
  const change = useChangeRole(person.id)
  const remove = useRemoveTeammate()
  const removeButton = useRef<HTMLButtonElement>(null)
  // Shows the choice at once, and goes back to the old one if it is refused.
  const role = change.isPending ? change.variables : person.role

  function removePerson() {
    // The promise settles even when the refreshed list has already removed this row.
    void remove.mutateAsync(person.id).then(
      () => {
        onChanged(`Removed ${person.email}.`)
      },
      () => undefined,
    )
  }

  return (
    <>
      <tr
        role="row"
        data-row={person.id}
        data-open={confirming}
        className="ruled-row managed-row person-row"
      >
        <th role="rowheader" scope="row" aria-label={person.email} className="managed-name">
          {person.email}
        </th>
        <td role="cell" className="person-role">
          {person.is_owner ? (
            standing(person)
          ) : (
            <select
              aria-label={`Role of ${person.email}`}
              className={selectClass}
              value={role}
              disabled={change.isPending}
              onChange={(event) => {
                change.mutate(event.target.value as Role, {
                  onSuccess: (saved) => {
                    onChanged(`${saved.email} is now ${standing(saved)}.`)
                  },
                })
              }}
            >
              {ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          )}
          {change.error !== null && (
            <p role="alert" className="mt-1 text-xs whitespace-normal text-danger">
              {change.error.message}
            </p>
          )}
        </td>
        <td role="cell" className="managed-actions">
          <div>
            {!person.is_owner && (
              <button
                ref={removeButton}
                type="button"
                className="row-action"
                data-danger="true"
                aria-expanded={confirming}
                aria-label={`Remove ${person.email}`}
                onClick={() => {
                  onConfirm(!confirming)
                }}
              >
                Remove
              </button>
            )}
          </div>
        </td>
      </tr>
      {confirming && (
        <tr role="row" data-row={`${person.id} remove`} className="managed-panel">
          <td role="cell" colSpan={COLUMNS.length + 1} data-danger="true">
            <ConfirmDelete
              label={`Remove ${person.email}`}
              noun="teammate"
              action={{ idle: 'Remove', pending: 'Removing…' }}
              pending={remove.isPending}
              error={remove.error}
              onDelete={removePerson}
              onKeep={() => {
                onConfirm(false)
                removeButton.current?.focus()
              }}
            >
              Remove <span className="font-medium">{person.email}</span>? Their account and API keys
              are deleted, and they are logged out straight away. Targets, scans and findings stay
              with the team.
            </ConfirmDelete>
          </td>
        </tr>
      )}
    </>
  )
}

interface PeopleTableProps {
  people: User[]
  onChanged: (message: string) => void
}

export function PeopleTable({ people, onChanged }: PeopleTableProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  // The owner first; everyone else stays in the order of the list, by email.
  const rows = [...people].sort((a, b) => Number(b.is_owner) - Number(a.is_owner))
  useRowMotion(bodyRef, `${rows.map((person) => person.id).join('\n')}\n${confirming ?? ''}`)

  return (
    <div className="ruled-frame">
      <table role="table" className="ruled-table">
        <caption className="sr-only">People</caption>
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
          {rows.map((person) => (
            <PersonRows
              key={person.id}
              person={person}
              confirming={confirming === person.id}
              onConfirm={(next) => {
                setConfirming(next ? person.id : null)
              }}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
