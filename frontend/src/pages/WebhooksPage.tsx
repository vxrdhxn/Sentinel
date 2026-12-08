import { useState, type SyntheticEvent } from 'react'

import {
  useCreateWebhook,
  useDeleteWebhook,
  useTestWebhook,
  useUpdateWebhook,
  useWebhooks,
} from '../api/queries.ts'
import type { Webhook, WebhookCreated, WebhookEvent } from '../api/types.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass, inputClass, primaryButtonClass } from '../components/styles.ts'
import { formatDateTime } from '../findings/events.ts'

const LINK_BUTTON =
  'cursor-pointer text-accent hover:underline focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none'

const EVENTS: { value: WebhookEvent; label: string }[] = [
  { value: 'scan.completed', label: 'Scan completed' },
  { value: 'scan.failed', label: 'Scan failed' },
]

const EVENT_LABELS: Record<string, string> = Object.fromEntries(
  EVENTS.map((event) => [event.value, event.label]),
)

function AddWebhookForm({ onDone }: { onDone: (created: WebhookCreated | null) => void }) {
  const mutation = useCreateWebhook()
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [events, setEvents] = useState<WebhookEvent[]>(['scan.completed', 'scan.failed'])

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate(
      { name: name.trim(), url: url.trim(), events, enabled: true },
      { onSuccess: onDone },
    )
  }

  const error = (field: string) => mutation.error?.fieldError(field)
  const otherError =
    mutation.error !== null && mutation.error.fieldErrors.length === 0
      ? mutation.error.message
      : null

  return (
    <form
      noValidate
      aria-label="Add webhook"
      onSubmit={submit}
      className="mb-6 space-y-4 rounded-lg border border-border bg-surface p-4"
    >
      <h2 className="text-sm font-semibold">Add a webhook</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor="webhook-name" className="font-medium">
            Name
          </label>
          <input
            id="webhook-name"
            value={name}
            maxLength={100}
            placeholder="Security channel"
            autoComplete="off"
            aria-invalid={error('name') !== undefined}
            onChange={(event) => {
              setName(event.target.value)
              if (mutation.error !== null) mutation.reset()
            }}
            className={inputClass}
          />
          {error('name') !== undefined && <p className="text-danger">{error('name')}</p>}
        </div>
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor="webhook-url" className="font-medium">
            URL
          </label>
          <input
            id="webhook-url"
            type="url"
            value={url}
            maxLength={2000}
            placeholder="https://hooks.example.com/sentinel"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={error('url') !== undefined}
            onChange={(event) => {
              setUrl(event.target.value)
              if (mutation.error !== null) mutation.reset()
            }}
            className={`${inputClass} font-mono`}
          />
          <p className="text-xs text-muted">HTTPS, on a public host.</p>
          {error('url') !== undefined && <p className="text-danger">{error('url')}</p>}
        </div>
      </div>
      <fieldset className="text-sm">
        <legend className="mb-1 font-medium">Events</legend>
        <div className="flex flex-wrap gap-4">
          {EVENTS.map((option) => (
            <label key={option.value} className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={events.includes(option.value)}
                onChange={(event) => {
                  setEvents((current) =>
                    event.target.checked
                      ? [...current, option.value]
                      : current.filter((value) => value !== option.value),
                  )
                  if (mutation.error !== null) mutation.reset()
                }}
              />
              {option.label}
            </label>
          ))}
        </div>
        {error('events') !== undefined && (
          <p className="mt-1 text-danger">Choose at least one event.</p>
        )}
      </fieldset>
      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={mutation.isPending} className={primaryButtonClass}>
          {mutation.isPending ? 'Adding…' : 'Add webhook'}
        </button>
        <button
          type="button"
          className={buttonClass}
          onClick={() => {
            onDone(null)
          }}
        >
          Cancel
        </button>
      </div>
    </form>
  )
}

/** The signing secret, shown once. It cannot be retrieved after this panel is closed. */
function SecretPanel({ created, onClose }: { created: WebhookCreated; onClose: () => void }) {
  const [copied, setCopied] = useState<boolean | null>(null)

  return (
    <section
      aria-label="Webhook secret"
      className="mb-6 space-y-3 rounded-lg border border-accent bg-surface p-4 text-sm"
    >
      <h2 className="font-semibold">Copy the signing secret for “{created.name}”</h2>
      <p className="text-muted">
        This is the only time it is shown. Give it to the receiving service so it can check the{' '}
        <code className="font-mono">X-Sentinel-Signature</code> header of each delivery.
      </p>
      <div className="flex flex-wrap gap-2">
        <input
          readOnly
          aria-label="Signing secret"
          value={created.secret}
          spellCheck={false}
          onFocus={(event) => {
            event.target.select()
          }}
          className={`${inputClass} min-w-0 flex-1 font-mono`}
        />
        <button
          type="button"
          className={buttonClass}
          onClick={() => {
            navigator.clipboard.writeText(created.secret).then(
              () => {
                setCopied(true)
              },
              () => {
                setCopied(false)
              },
            )
          }}
        >
          Copy
        </button>
        <button type="button" className={primaryButtonClass} onClick={onClose}>
          Done
        </button>
      </div>
      {copied !== null && (
        <p role="status" className="text-xs text-muted">
          {copied
            ? 'Copied to the clipboard.'
            : 'Could not copy; select the secret and copy it yourself.'}
        </p>
      )}
    </section>
  )
}

function LastDelivery({ webhook }: { webhook: Webhook }) {
  if (webhook.last_delivery_at === null) return <span className="text-muted">Never</span>
  const when = formatDateTime(webhook.last_delivery_at)
  if (webhook.last_error !== null) {
    return (
      <span className="text-danger">
        Failed {when}: {webhook.last_error}
      </span>
    )
  }
  return (
    <span>
      Delivered {when} (HTTP {webhook.last_status_code ?? '—'})
    </span>
  )
}

function WebhookRow({ webhook }: { webhook: Webhook }) {
  const update = useUpdateWebhook(webhook.id)
  const test = useTestWebhook(webhook.id)
  const remove = useDeleteWebhook()
  const error = update.error ?? test.error ?? remove.error

  return (
    <tr>
      <th scope="row" className="px-4 py-3 text-left font-medium">
        {webhook.name}
      </th>
      <td className="max-w-xs px-4 py-3 font-mono break-all">{webhook.url}</td>
      <td className="px-4 py-3">
        {webhook.events.map((event) => EVENT_LABELS[event] ?? event).join(', ')}
      </td>
      <td className="px-4 py-3 whitespace-nowrap">{webhook.enabled ? 'Enabled' : 'Disabled'}</td>
      <td className="px-4 py-3">
        <LastDelivery webhook={webhook} />
      </td>
      <td className="px-4 py-3 whitespace-nowrap">
        <div className="flex justify-end gap-3">
          <button
            type="button"
            className={LINK_BUTTON}
            disabled={test.isPending}
            aria-label={`Send test to ${webhook.name}`}
            onClick={() => {
              test.mutate(undefined)
            }}
          >
            {test.isPending ? 'Sending…' : 'Send test'}
          </button>
          <button
            type="button"
            className={LINK_BUTTON}
            disabled={update.isPending}
            aria-label={`${webhook.enabled ? 'Disable' : 'Enable'} ${webhook.name}`}
            onClick={() => {
              update.mutate({ enabled: !webhook.enabled })
            }}
          >
            {webhook.enabled ? 'Disable' : 'Enable'}
          </button>
          <button
            type="button"
            className={`${LINK_BUTTON} text-danger`}
            disabled={remove.isPending}
            aria-label={`Delete ${webhook.name}`}
            onClick={() => {
              remove.mutate(webhook.id)
            }}
          >
            Delete
          </button>
        </div>
        {error !== null && (
          <p role="alert" className="mt-1 text-right text-xs text-danger">
            {error.message}
          </p>
        )}
      </td>
    </tr>
  )
}

/** Webhooks (#150): send scan results to chat, ticketing or CI. Admins only. */
export function WebhooksPage() {
  const webhooks = useWebhooks()
  const [adding, setAdding] = useState(false)
  const [created, setCreated] = useState<WebhookCreated | null>(null)

  return (
    <>
      <PageHeader
        title="Webhooks"
        description="Tell other systems, such as chat or ticketing, when a scan completes or fails."
        actions={
          adding || created !== null || webhooks.isError ? undefined : (
            <button
              type="button"
              className={primaryButtonClass}
              onClick={() => {
                setAdding(true)
              }}
            >
              Add webhook
            </button>
          )
        }
      />

      {adding && (
        <AddWebhookForm
          onDone={(result) => {
            setAdding(false)
            setCreated(result)
          }}
        />
      )}

      {created !== null && (
        <SecretPanel
          created={created}
          onClose={() => {
            setCreated(null)
          }}
        />
      )}

      {webhooks.isPending ? (
        <LoadingState label="Loading webhooks…" />
      ) : webhooks.isError ? (
        <ErrorState
          title="Could not load webhooks"
          message={webhooks.error.message}
          onRetry={() => {
            void webhooks.refetch()
          }}
        />
      ) : webhooks.data.items.length === 0 ? (
        <EmptyState
          title="No webhooks"
          description="Add a webhook to post scan results to another service as they happen."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="min-w-full divide-y divide-border text-sm">
            <caption className="sr-only">Webhooks</caption>
            <thead className="bg-surface-muted text-left text-xs font-medium tracking-wide text-muted uppercase">
              <tr>
                {['Name', 'URL', 'Events', 'State', 'Last delivery'].map((heading) => (
                  <th key={heading} scope="col" className="px-4 py-3">
                    {heading}
                  </th>
                ))}
                <th scope="col" className="px-4 py-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {webhooks.data.items.map((webhook) => (
                <WebhookRow key={webhook.id} webhook={webhook} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
