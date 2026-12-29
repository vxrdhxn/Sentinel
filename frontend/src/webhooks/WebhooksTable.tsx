import { useRef, useState } from 'react'

import { useDeleteWebhook, useTestWebhook, useUpdateWebhook } from '../api/queries.ts'
import type { Webhook } from '../api/types.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'
import { formatDateTime } from '../findings/events.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { eventLabels, lastDelivery, splitUrl } from './format.ts'

const COLUMNS = ['Webhook', 'Last delivery', 'Notify me when']

/** The last delivery, in words and as the line to the receiver: whole, broken or not drawn yet. */
function DeliveryCell({ webhook }: { webhook: Webhook }) {
  const delivery = lastDelivery(webhook)
  return (
    <td role="cell" className="webhook-delivery" data-state={delivery.state}>
      <p className="webhook-delivery-label">{delivery.label}</p>
      <span aria-hidden="true" className="webhook-line" />
      {webhook.last_delivery_at !== null && (
        <p className="webhook-delivery-detail">
          {delivery.detail !== null && <span>{delivery.detail}</span>}{' '}
          <span>{formatDateTime(webhook.last_delivery_at)}</span>
        </p>
      )}
    </td>
  )
}

/** What a test did, for the page's status line. */
function testResult(webhook: Webhook): string {
  const delivery = lastDelivery(webhook)
  return delivery.state === 'failed'
    ? `The test to ${webhook.name} failed. ${delivery.detail ?? ''}.`
    : `The test to ${webhook.name} was delivered.`
}

interface WebhookRowsProps {
  webhook: Webhook
  added: boolean
  confirming: boolean
  onConfirm: (confirming: boolean) => void
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

/** One webhook, and beneath it the question asked before deleting it. */
function WebhookRows({ webhook, added, confirming, onConfirm, onChanged }: WebhookRowsProps) {
  const update = useUpdateWebhook(webhook.id)
  const test = useTestWebhook(webhook.id)
  const remove = useDeleteWebhook()
  const deleteButton = useRef<HTMLButtonElement>(null)
  const { host, path } = splitUrl(webhook.url)
  const error = update.error ?? test.error

  function deleteWebhook() {
    // The promise settles even when the refreshed list has already removed this row.
    void remove.mutateAsync(webhook.id).then(
      () => {
        onChanged(`Deleted ${webhook.name}.`)
      },
      () => undefined,
    )
  }

  return (
    <>
      <tr
        role="row"
        data-row={webhook.id}
        data-added={added}
        data-open={confirming}
        data-enabled={webhook.enabled}
        data-failed={webhook.enabled && lastDelivery(webhook).state === 'failed'}
        className="ruled-row managed-row webhook-row"
      >
        <th role="rowheader" scope="row" aria-label={webhook.name} className="managed-name">
          {webhook.name}
          <p className="font-mono text-sm font-normal">
            {host}
            <span className="text-muted">{path}</span>
          </p>
        </th>
        <DeliveryCell webhook={webhook} />
        <td role="cell" className="webhook-sends">
          {!webhook.enabled && <p className="font-medium">Disabled</p>}
          <ul>
            {eventLabels(webhook.events).map((label) => (
              <li key={label}>{label}</li>
            ))}
          </ul>
        </td>
        <td role="cell" className="managed-actions">
          <div>
            <button
              type="button"
              className="row-action"
              disabled={test.isPending}
              aria-label={`Send test to ${webhook.name}`}
              onClick={() => {
                update.reset()
                test.mutate(undefined, {
                  onSuccess: (saved) => {
                    onChanged(testResult(saved))
                  },
                })
              }}
            >
              {test.isPending ? 'Sending…' : 'Send test'}
            </button>
            <button
              type="button"
              className="row-action"
              disabled={update.isPending}
              aria-label={`${webhook.enabled ? 'Disable' : 'Enable'} ${webhook.name}`}
              onClick={() => {
                test.reset()
                update.mutate(
                  { enabled: !webhook.enabled },
                  {
                    onSuccess: (saved) => {
                      onChanged(`${saved.enabled ? 'Enabled' : 'Disabled'} ${saved.name}.`)
                    },
                  },
                )
              }}
            >
              {webhook.enabled ? 'Disable' : 'Enable'}
            </button>
            <button
              ref={deleteButton}
              type="button"
              className="row-action"
              data-danger="true"
              aria-expanded={confirming}
              aria-label={`Delete ${webhook.name}`}
              onClick={() => {
                onConfirm(!confirming)
              }}
            >
              Delete
            </button>
          </div>
          {error !== null && (
            <p role="alert" className="mt-1 text-xs whitespace-normal text-danger">
              {error.message}
            </p>
          )}
        </td>
      </tr>
      {confirming && (
        <tr role="row" data-row={`${webhook.id} delete`} className="managed-panel">
          <td role="cell" colSpan={COLUMNS.length + 1} data-danger="true">
            <ConfirmDelete
              label={`Delete ${webhook.name}`}
              noun="webhook"
              pending={remove.isPending}
              error={remove.error}
              onDelete={deleteWebhook}
              onKeep={() => {
                onConfirm(false)
                deleteButton.current?.focus()
              }}
            >
              Delete <span className="font-medium">{webhook.name}</span>? Its signing secret is
              deleted too, so adding it again means giving {host} a new one.
              {webhook.enabled && ' To stop sending for now, disable it instead.'}
            </ConfirmDelete>
          </td>
        </tr>
      )}
    </>
  )
}

interface WebhooksTableProps {
  webhooks: Webhook[]
  addedId: string | null
  onChanged: (message: string) => void
}

export function WebhooksTable({ webhooks, addedId, onChanged }: WebhooksTableProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  const order = webhooks.map((webhook) => webhook.id).join('\n')
  useRowMotion(bodyRef, `${order}\n${confirming ?? ''}`)

  return (
    <div className="ruled-frame">
      <table role="table" className="ruled-table">
        <caption className="sr-only">Webhooks</caption>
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
          {webhooks.map((webhook) => (
            <WebhookRows
              key={webhook.id}
              webhook={webhook}
              added={webhook.id === addedId}
              confirming={confirming === webhook.id}
              onConfirm={(next) => {
                setConfirming(next ? webhook.id : null)
              }}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
