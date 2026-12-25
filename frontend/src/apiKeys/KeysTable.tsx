import { useRef, useState, type CSSProperties } from 'react'

import { useRevokeApiKey } from '../api/queries.ts'
import type { ApiKey } from '../api/types.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'
import { formatDateTime } from '../findings/events.ts'
import { formatDate } from '../findings/format.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { keyLife } from './life.ts'

const COLUMNS = ['Key', 'Time left', 'Last used']

/** How long the key still works, in words and as a line that runs out. */
function KeyLifeCell({ apiKey }: { apiKey: ApiKey }) {
  const life = keyLife(apiKey)
  return (
    <td role="cell" className="key-life" data-state={life.state}>
      <p className="key-life-label">{life.label}</p>
      {life.state !== 'unlimited' && (
        <span aria-hidden="true" className="key-life-track">
          <span style={{ '--share': life.share } as CSSProperties} />
        </span>
      )}
      <p className="key-life-dates">
        <span>Created {formatDate(apiKey.created_at)}</span>{' '}
        {apiKey.expires_at !== null && (
          <span>
            {life.state === 'expired' ? 'Ended' : 'Ends'} {formatDate(apiKey.expires_at)}
          </span>
        )}
      </p>
    </td>
  )
}

/** What revoking this key would change. */
function revokeConsequence(apiKey: ApiKey): string {
  if (keyLife(apiKey).state === 'expired') {
    return 'It has already stopped working; this removes it from your list.'
  }
  const lastUse =
    apiKey.last_used_at === null
      ? 'It has never been used.'
      : `It was last used ${formatDateTime(apiKey.last_used_at)}.`
  return `${lastUse} Anything using it is refused straight away, and it cannot be brought back.`
}

interface KeyRowsProps {
  apiKey: ApiKey
  added: boolean
  confirming: boolean
  onConfirm: (confirming: boolean) => void
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

/** One key, and beneath it the question asked before revoking it. */
function KeyRows({ apiKey, added, confirming, onConfirm, onChanged }: KeyRowsProps) {
  const revoke = useRevokeApiKey()
  const revokeButton = useRef<HTMLButtonElement>(null)

  function revokeKey() {
    // The promise settles even when the refreshed list has already removed this row.
    void revoke.mutateAsync(apiKey.id).then(
      () => {
        onChanged(`Revoked ${apiKey.name}.`)
      },
      () => undefined,
    )
  }

  return (
    <>
      <tr
        role="row"
        data-row={apiKey.id}
        data-added={added}
        data-open={confirming}
        data-expired={keyLife(apiKey).state === 'expired'}
        className="ruled-row managed-row key-row"
      >
        <th role="rowheader" scope="row" aria-label={apiKey.name} className="managed-name">
          {apiKey.name}
          <p className="font-mono text-sm font-normal text-muted">{apiKey.prefix}…</p>
        </th>
        <KeyLifeCell apiKey={apiKey} />
        <td role="cell" className="key-used">
          {apiKey.last_used_at === null ? (
            'Never used'
          ) : (
            <>
              <span className="key-used-label">Last used </span>
              {formatDateTime(apiKey.last_used_at)}
            </>
          )}
        </td>
        <td role="cell" className="managed-actions">
          <div>
            <button
              ref={revokeButton}
              type="button"
              className="row-action"
              data-danger="true"
              aria-expanded={confirming}
              aria-label={`Revoke ${apiKey.name}`}
              onClick={() => {
                onConfirm(!confirming)
              }}
            >
              Revoke
            </button>
          </div>
        </td>
      </tr>
      {confirming && (
        <tr role="row" data-row={`${apiKey.id} revoke`} className="managed-panel">
          <td role="cell" colSpan={COLUMNS.length + 1} data-danger="true">
            <ConfirmDelete
              label={`Revoke ${apiKey.name}`}
              noun="key"
              action={{ idle: 'Revoke', pending: 'Revoking…' }}
              pending={revoke.isPending}
              error={revoke.error}
              onDelete={revokeKey}
              onKeep={() => {
                onConfirm(false)
                revokeButton.current?.focus()
              }}
            >
              Revoke <span className="font-medium">{apiKey.name}</span>? {revokeConsequence(apiKey)}
            </ConfirmDelete>
          </td>
        </tr>
      )}
    </>
  )
}

interface KeysTableProps {
  apiKeys: ApiKey[]
  addedId: string | null
  onChanged: (message: string) => void
}

export function KeysTable({ apiKeys, addedId, onChanged }: KeysTableProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  const order = apiKeys.map((apiKey) => apiKey.id).join('\n')
  useRowMotion(bodyRef, `${order}\n${confirming ?? ''}`)

  return (
    <div className="ruled-frame">
      <table role="table" className="ruled-table">
        <caption className="sr-only">API keys</caption>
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
          {apiKeys.map((apiKey) => (
            <KeyRows
              key={apiKey.id}
              apiKey={apiKey}
              added={apiKey.id === addedId}
              confirming={confirming === apiKey.id}
              onConfirm={(next) => {
                setConfirming(next ? apiKey.id : null)
              }}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
