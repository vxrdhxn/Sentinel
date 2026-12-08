import { useState, type SyntheticEvent } from 'react'

import { useApiKeys, useCreateApiKey, useRevokeApiKey } from '../api/queries.ts'
import type { ApiKey, ApiKeyCreated } from '../api/types.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass, inputClass, primaryButtonClass } from '../components/styles.ts'
import { formatDateTime } from '../findings/events.ts'
import { formatDate } from '../findings/format.ts'

const LINK_BUTTON =
  'cursor-pointer text-danger hover:underline focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none'

const EXPIRY_OPTIONS = [
  { value: '30', label: '30 days' },
  { value: '90', label: '90 days' },
  { value: '365', label: '1 year' },
  { value: '', label: 'Never' },
] as const

function CreateKeyForm({ onDone }: { onDone: (created: ApiKeyCreated | null) => void }) {
  const mutation = useCreateApiKey()
  const [name, setName] = useState('')
  const [expiry, setExpiry] = useState<string>('90')

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate(
      { name: name.trim(), expires_in_days: expiry === '' ? null : Number(expiry) },
      { onSuccess: onDone },
    )
  }

  const nameError = mutation.error?.fieldError('name')
  const otherError =
    mutation.error !== null && nameError === undefined ? mutation.error.message : null

  return (
    <form
      noValidate
      aria-label="Create API key"
      onSubmit={submit}
      className="mb-6 space-y-4 rounded-lg border border-border bg-surface p-4"
    >
      <h2 className="text-sm font-semibold">Create an API key</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor="api-key-name" className="font-medium">
            Name
          </label>
          <input
            id="api-key-name"
            value={name}
            maxLength={100}
            placeholder="CI pipeline"
            autoComplete="off"
            aria-invalid={nameError !== undefined}
            onChange={(event) => {
              setName(event.target.value)
              if (mutation.error !== null) mutation.reset()
            }}
            className={inputClass}
          />
          <p className="text-xs text-muted">Where the key is used, so you can recognize it.</p>
          {nameError !== undefined && <p className="text-danger">{nameError}</p>}
        </div>
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor="api-key-expiry" className="font-medium">
            Expires after
          </label>
          <select
            id="api-key-expiry"
            value={expiry}
            onChange={(event) => {
              setExpiry(event.target.value)
            }}
            className={inputClass}
          >
            {EXPIRY_OPTIONS.map((option) => (
              <option key={option.label} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>
      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={mutation.isPending} className={primaryButtonClass}>
          {mutation.isPending ? 'Creating…' : 'Create key'}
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

/** The new key, shown once. It cannot be retrieved after this panel is closed. */
function NewKeyPanel({ created, onClose }: { created: ApiKeyCreated; onClose: () => void }) {
  const [copied, setCopied] = useState<boolean | null>(null)

  async function copy() {
    try {
      await navigator.clipboard.writeText(created.key)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <section
      aria-label="New API key"
      className="mb-6 space-y-3 rounded-lg border border-accent bg-surface p-4 text-sm"
    >
      <h2 className="font-semibold">Copy your new key for “{created.name}”</h2>
      <p className="text-muted">
        This is the only time it is shown. Store it somewhere safe, such as your CI secret store.
        Send it as <code className="font-mono">Authorization: Bearer &lt;key&gt;</code>.
      </p>
      <div className="flex flex-wrap gap-2">
        <input
          readOnly
          aria-label="API key"
          value={created.key}
          spellCheck={false}
          onFocus={(event) => {
            event.target.select()
          }}
          className={`${inputClass} min-w-0 flex-1 font-mono`}
        />
        <button type="button" className={buttonClass} onClick={() => void copy()}>
          Copy
        </button>
        <button type="button" className={primaryButtonClass} onClick={onClose}>
          Done
        </button>
      </div>
      <p role="status" aria-live="polite" className="text-xs text-muted empty:hidden">
        {copied === true
          ? 'Copied to the clipboard.'
          : copied === false
            ? 'Could not copy; select the key and copy it yourself.'
            : null}
      </p>
    </section>
  )
}

function expiryLabel(key: ApiKey): string {
  if (key.expires_at === null) return 'Never'
  const expired = new Date(key.expires_at).getTime() <= Date.now()
  return expired ? `Expired ${formatDate(key.expires_at)}` : formatDate(key.expires_at)
}

function KeyRow({ apiKey }: { apiKey: ApiKey }) {
  const revoke = useRevokeApiKey()
  return (
    <tr>
      <th scope="row" className="px-4 py-3 text-left font-medium">
        {apiKey.name}
      </th>
      <td className="px-4 py-3 font-mono whitespace-nowrap">{apiKey.prefix}…</td>
      <td className="px-4 py-3 whitespace-nowrap">{formatDate(apiKey.created_at)}</td>
      <td className="px-4 py-3 whitespace-nowrap">
        {apiKey.last_used_at === null ? 'Never' : formatDateTime(apiKey.last_used_at)}
      </td>
      <td className="px-4 py-3 whitespace-nowrap">{expiryLabel(apiKey)}</td>
      <td className="px-4 py-3 text-right whitespace-nowrap">
        <button
          type="button"
          className={LINK_BUTTON}
          disabled={revoke.isPending}
          aria-label={`Revoke ${apiKey.name}`}
          onClick={() => {
            revoke.mutate(apiKey.id)
          }}
        >
          Revoke
        </button>
        {revoke.error !== null && (
          <p role="alert" className="mt-1 text-xs text-danger">
            {revoke.error.message}
          </p>
        )}
      </td>
    </tr>
  )
}

/** Personal API keys (#144): let scripts and CI call the API as the signed-in user. */
export function ApiKeysPage() {
  const keys = useApiKeys()
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState<ApiKeyCreated | null>(null)

  return (
    <>
      <PageHeader
        title="API keys"
        description="Let scripts and CI jobs call the Sentinel API as you, with your role's permissions."
        actions={
          creating || created !== null ? undefined : (
            <button
              type="button"
              className={primaryButtonClass}
              onClick={() => {
                setCreating(true)
              }}
            >
              Create key
            </button>
          )
        }
      />

      {creating && (
        <CreateKeyForm
          onDone={(result) => {
            setCreating(false)
            setCreated(result)
          }}
        />
      )}

      {created !== null && (
        <NewKeyPanel
          created={created}
          onClose={() => {
            setCreated(null)
          }}
        />
      )}

      {keys.isPending ? (
        <LoadingState label="Loading API keys…" />
      ) : keys.isError ? (
        <ErrorState
          title="Could not load API keys"
          message={keys.error.message}
          onRetry={() => {
            void keys.refetch()
          }}
        />
      ) : keys.data.items.length === 0 ? (
        <EmptyState
          title="No API keys"
          description="Create a key to call the API from a script or a CI pipeline without your password."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="min-w-full divide-y divide-border text-sm">
            <caption className="sr-only">API keys</caption>
            <thead className="bg-surface-muted text-left text-xs font-medium tracking-wide text-muted uppercase">
              <tr>
                <th scope="col" className="px-4 py-3">
                  Name
                </th>
                <th scope="col" className="px-4 py-3">
                  Key
                </th>
                <th scope="col" className="px-4 py-3">
                  Created
                </th>
                <th scope="col" className="px-4 py-3">
                  Last used
                </th>
                <th scope="col" className="px-4 py-3">
                  Expires
                </th>
                <th scope="col" className="px-4 py-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {keys.data.items.map((apiKey) => (
                <KeyRow key={apiKey.id} apiKey={apiKey} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
