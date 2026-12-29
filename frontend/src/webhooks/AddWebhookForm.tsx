import { useId, useState, type SyntheticEvent } from 'react'

import { useCreateWebhook } from '../api/queries.ts'
import type { WebhookCreated, WebhookEvent } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { EVENTS } from './format.ts'

interface AddWebhookFormProps {
  onCreated: (created: WebhookCreated) => void
  onCancel: () => void
}

export function AddWebhookForm({ onCreated, onCancel }: AddWebhookFormProps) {
  const mutation = useCreateWebhook()
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [events, setEvents] = useState<WebhookEvent[]>(EVENTS.map((event) => event.value))
  const eventsErrorId = useId()

  function clearErrors() {
    if (mutation.error !== null) mutation.reset()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate(
      { name: name.trim(), url: url.trim(), events, enabled: true },
      { onSuccess: onCreated },
    )
  }

  const eventsError = mutation.error?.fieldError('events') !== undefined
  const otherError =
    mutation.error !== null && mutation.error.fieldErrors.length === 0
      ? mutation.error.message
      : null

  return (
    <form
      noValidate
      aria-label="Add webhook"
      onSubmit={submit}
      className="webhook-form unrolls mb-8 space-y-5 border-y border-fg bg-surface p-5 text-sm"
    >
      <h2 className="text-lg font-semibold tracking-tight">Add a webhook</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          name="name"
          label="Name"
          hint="Who receives the results, so you can recognize it."
          error={mutation.error?.fieldError('name')}
          autoFocus
          value={name}
          maxLength={100}
          placeholder="Security channel"
          autoComplete="off"
          onChange={(event) => {
            setName(event.target.value)
            clearErrors()
          }}
        />
        <TextField
          name="url"
          type="url"
          label="URL"
          hint="HTTPS, on a public host."
          error={mutation.error?.fieldError('url')}
          value={url}
          maxLength={2000}
          placeholder="https://hooks.example.com/sentinel"
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => {
            setUrl(event.target.value)
            clearErrors()
          }}
        />
      </div>
      <fieldset className="space-y-2" aria-describedby={eventsError ? eventsErrorId : undefined}>
        <legend className="font-medium">Notify me when</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {EVENTS.map((option) => (
            <label key={option.value} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={events.includes(option.value)}
                onChange={(event) => {
                  setEvents(
                    event.target.checked
                      ? [...events, option.value]
                      : events.filter((value) => value !== option.value),
                  )
                  clearErrors()
                }}
              />
              {option.label}
            </label>
          ))}
        </div>
        {eventsError && (
          <p id={eventsErrorId} role="alert" className="text-danger">
            Choose at least one event.
          </p>
        )}
      </fieldset>
      {otherError !== null && (
        <p role="alert" className="text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" variant="primary" loading={mutation.isPending}>
          {mutation.isPending ? 'Adding…' : 'Add webhook'}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
