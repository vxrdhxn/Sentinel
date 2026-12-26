import { useState, type SyntheticEvent } from 'react'

import { useCreateApiKey } from '../api/queries.ts'
import type { ApiKeyCreated } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { SelectField, TextField } from '../components/Field.tsx'
import { formatDate } from '../findings/format.ts'
import { expiryDate } from './life.ts'

const EXPIRY_OPTIONS = [
  { value: '30', label: '30 days' },
  { value: '90', label: '90 days' },
  { value: '365', label: '1 year' },
  { value: '', label: 'Never' },
] as const

/** What the chosen expiry means, before the key exists. */
function expiryHint(expiry: string): string {
  if (expiry === '') return 'Works until you revoke it.'
  return `Stops working on ${formatDate(expiryDate(Number(expiry)))}.`
}

interface CreateKeyFormProps {
  onCreated: (created: ApiKeyCreated) => void
  onCancel: () => void
}

export function CreateKeyForm({ onCreated, onCancel }: CreateKeyFormProps) {
  const mutation = useCreateApiKey()
  const [name, setName] = useState('')
  const [expiry, setExpiry] = useState<string>('90')

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate(
      { name: name.trim(), expires_in_days: expiry === '' ? null : Number(expiry) },
      { onSuccess: onCreated },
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
      className="unrolls mb-8 space-y-5 border-y border-fg bg-surface p-5"
    >
      <h2 className="text-lg font-semibold tracking-tight">Create an API key</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          name="name"
          label="Name"
          hint="Where the key is used, so you can recognize it."
          error={nameError}
          autoFocus
          value={name}
          maxLength={100}
          placeholder="CI pipeline"
          autoComplete="off"
          onChange={(event) => {
            setName(event.target.value)
            if (mutation.error !== null) mutation.reset()
          }}
        />
        <SelectField
          name="expiry"
          label="Expires after"
          hint={expiryHint(expiry)}
          value={expiry}
          onChange={(event) => {
            setExpiry(event.target.value)
          }}
        >
          {EXPIRY_OPTIONS.map((option) => (
            <option key={option.label} value={option.value}>
              {option.label}
            </option>
          ))}
        </SelectField>
      </div>
      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" variant="primary" loading={mutation.isPending}>
          {mutation.isPending ? 'Creating…' : 'Create key'}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
