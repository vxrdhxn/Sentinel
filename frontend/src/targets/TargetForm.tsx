import { useState, type SyntheticEvent } from 'react'

import type { ApiError } from '../api/errors.ts'
import { useRegisterTarget, useUpdateTarget } from '../api/queries.ts'
import type { RepositoryProvider, RepositoryTarget } from '../api/types.ts'
import { mayUseServer } from '../auth/account.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { SelectField, TextField } from '../components/Field.tsx'
import { TargetSourceFields } from './TargetSourceFields.tsx'
import {
  hasErrors,
  parseAwsUrl,
  parseClusterUrl,
  PROVIDER_LABELS,
  PROVIDERS,
  toRepositoryTarget,
  validateTarget,
  type TargetErrors,
  type TargetField,
  type TargetFormValues,
} from './validation.ts'

const EMPTY: TargetFormValues = {
  id: '',
  provider: '',
  url: '',
  defaultBranch: '',
  context: '',
  namespaces: '',
  profile: '',
  regions: '',
  buckets: '',
}

/** Field errors from the API, with a 409 shown on the ID field. */
function serverErrors(error: ApiError | null): TargetErrors {
  if (error === null) return {}
  if (error.kind === 'conflict') return { id: 'A target with this ID already exists.' }
  const errors: TargetErrors = {}
  for (const field of ['id', 'provider', 'url', 'default_branch'] as const) {
    const message = error.fieldError(field)
    if (message !== undefined) errors[field] = message
  }
  return errors
}

interface TargetFormProps {
  /** Edit this target instead of adding a new one; its ID cannot change. */
  target?: RepositoryTarget
  onSaved: (target: RepositoryTarget) => void
  onCancel: () => void
}

function toFormValues(target: RepositoryTarget): TargetFormValues {
  return {
    id: target.id,
    provider: target.provider,
    url: usesServer(target.provider) ? '' : target.url,
    defaultBranch: target.default_branch ?? '',
    ...parseClusterUrl(target.url),
    ...parseAwsUrl(target.url),
  }
}

/** Read with the server's own credentials, so only for whoever may use them. */
function usesServer(provider: RepositoryProvider): boolean {
  return provider === 'kubernetes' || provider === 'aws'
}

/** Adds a repository target, or edits one when `target` is given. */
export function TargetForm({ target, onSaved, onCancel }: TargetFormProps) {
  const editing = target !== undefined
  const serverAccess = mayUseServer(useSession().user)
  const providers = PROVIDERS.filter((provider) => serverAccess || !usesServer(provider))
  const register = useRegisterTarget()
  const change = useUpdateTarget(target?.id ?? '')
  const mutation = editing ? change : register
  const labels = editing
    ? { submit: 'Save changes', pending: 'Saving…' }
    : { submit: 'Add target', pending: 'Adding…' }
  const [values, setValues] = useState<TargetFormValues>(() =>
    target === undefined ? EMPTY : toFormValues(target),
  )
  const [submitted, setSubmitted] = useState(false)

  // After the first submit, client errors update as the user types.
  const clientErrors = submitted ? validateTarget(values) : {}
  const apiErrors = serverErrors(mutation.error)
  const errorFor = (field: TargetField) => clientErrors[field] ?? apiErrors[field]
  const otherError =
    mutation.error !== null &&
    mutation.error.kind !== 'conflict' &&
    mutation.error.fieldErrors.length === 0
      ? mutation.error.message
      : null

  function update(changes: Partial<TargetFormValues>) {
    setValues((current) => ({ ...current, ...changes }))
    if (mutation.error !== null) mutation.reset()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (hasErrors(validateTarget(values))) return
    const next = toRepositoryTarget(values)
    const done = {
      onSuccess: (saved: RepositoryTarget) => {
        onSaved(saved)
      },
    }
    if (editing) {
      change.mutate(
        { provider: next.provider, url: next.url, default_branch: next.default_branch },
        done,
      )
    } else {
      register.mutate(next, done)
    }
  }

  return (
    <form
      noValidate
      onSubmit={submit}
      aria-label={editing ? 'Edit target' : 'Add target'}
      className={`space-y-5 ${editing ? '' : 'unrolls mb-8 border-y border-fg bg-surface p-5'}`}
    >
      {!editing && <h2 className="text-lg font-semibold tracking-tight">Add a target</h2>}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="ID"
          hint={
            editing
              ? 'The ID cannot change: scans and findings refer to it.'
              : "Letters, digits, '.', '_' or '-'. Used to reference the target in scans."
          }
          error={errorFor('id')}
          readOnly={editing}
          autoFocus={!editing}
          value={values.id}
          placeholder="payments-service"
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => {
            update({ id: event.target.value })
          }}
        />
        <SelectField
          label="Provider"
          error={errorFor('provider')}
          value={values.provider}
          onChange={(event) => {
            update({ provider: event.target.value as RepositoryProvider | '' })
          }}
        >
          <option value="">Choose a provider…</option>
          {providers.map((provider) => (
            <option key={provider} value={provider}>
              {PROVIDER_LABELS[provider]}
            </option>
          ))}
        </SelectField>
        <TargetSourceFields
          serverAccess={serverAccess}
          values={values}
          errorFor={errorFor}
          onChange={update}
        />
      </div>

      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}

      <div className="flex gap-2">
        <Button type="submit" variant="primary" loading={mutation.isPending}>
          {mutation.isPending ? labels.pending : labels.submit}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
