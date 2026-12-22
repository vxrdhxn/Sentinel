import { useId, useState, type ReactNode, type SyntheticEvent } from 'react'

import type { ApiError } from '../api/errors.ts'
import {
  useAwsProfiles,
  useKubernetesContexts,
  useRegisterTarget,
  useUpdateTarget,
} from '../api/queries.ts'
import type { RepositoryProvider, RepositoryTarget } from '../api/types.ts'
import { buttonClass, inputClass, primaryButtonClass, selectClass } from '../components/styles.ts'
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

interface FieldProps {
  label: string
  hint?: string
  error: string | undefined
  children: (props: {
    id: string
    'aria-invalid': boolean
    'aria-describedby'?: string
  }) => ReactNode
}

function Field({ label, hint, error, children }: FieldProps) {
  const id = useId()
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ')
  return (
    <div className="flex flex-col gap-1 text-sm">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      {children({
        id,
        'aria-invalid': error !== undefined,
        ...(describedBy !== '' ? { 'aria-describedby': describedBy } : {}),
      })}
      {hint !== undefined && (
        <p id={`${id}-hint`} className="text-xs text-muted">
          {hint}
        </p>
      )}
      {error !== undefined && (
        <p id={`${id}-error`} className="text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

interface AddTargetFormProps {
  /** Edit this target instead of adding a new one; its ID cannot change. */
  target?: RepositoryTarget
  onCreated: (target: RepositoryTarget) => void
  onCancel: () => void
}

function toFormValues(target: RepositoryTarget): TargetFormValues {
  return {
    id: target.id,
    provider: target.provider,
    url: target.provider === 'kubernetes' || target.provider === 'aws' ? '' : target.url,
    defaultBranch: target.default_branch ?? '',
    ...parseClusterUrl(target.url),
    ...parseAwsUrl(target.url),
  }
}

/** Adds a repository target, or edits one when `target` is given. */
export function AddTargetForm({ target, onCreated, onCancel }: AddTargetFormProps) {
  const editing = target !== undefined
  const register = useRegisterTarget()
  const change = useUpdateTarget(target?.id ?? '')
  const mutation = editing ? change : register
  const [values, setValues] = useState<TargetFormValues>(() =>
    target === undefined ? EMPTY : toFormValues(target),
  )
  const [submitted, setSubmitted] = useState(false)
  const cluster = values.provider === 'kubernetes'
  const contexts = useKubernetesContexts(cluster)
  const contextListId = useId()
  const aws = values.provider === 'aws'
  const profiles = useAwsProfiles(aws)
  const profileListId = useId()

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
        onCreated(saved)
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
      className="mb-6 space-y-4 rounded-lg border border-border bg-surface p-4"
    >
      <h2 className="text-sm font-semibold">{editing ? `Edit ${target.id}` : 'Add a target'}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="ID"
          hint={
            editing
              ? 'The ID cannot change: scans and findings refer to it.'
              : "Letters, digits, '.', '_' or '-'. Used to reference the target in scans."
          }
          error={errorFor('id')}
        >
          {(props) => (
            <input
              {...props}
              readOnly={editing}
              value={values.id}
              placeholder="payments-service"
              autoComplete="off"
              onChange={(event) => {
                update({ id: event.target.value })
              }}
              className={inputClass}
            />
          )}
        </Field>
        <Field label="Provider" error={errorFor('provider')}>
          {(props) => (
            <select
              {...props}
              value={values.provider}
              onChange={(event) => {
                update({ provider: event.target.value as RepositoryProvider | '' })
              }}
              className={`${selectClass} w-full`}
            >
              <option value="">Choose a provider…</option>
              {PROVIDERS.map((provider) => (
                <option key={provider} value={provider}>
                  {PROVIDER_LABELS[provider]}
                </option>
              ))}
            </select>
          )}
        </Field>
        {cluster ? (
          <>
            <Field
              label="Kubeconfig context"
              hint={
                contexts.data?.enabled === false
                  ? 'Kubernetes targets are off on this server (KUBERNETES_ENABLED).'
                  : 'A context in the server’s kubeconfig, or in-cluster. Credentials stay on the server.'
              }
              error={errorFor('context') ?? errorFor('url')}
            >
              {(props) => (
                <>
                  <input
                    {...props}
                    value={values.context}
                    list={contextListId}
                    placeholder="prod-cluster"
                    autoComplete="off"
                    spellCheck={false}
                    onChange={(event) => {
                      update({ context: event.target.value })
                    }}
                    className={inputClass}
                  />
                  <datalist id={contextListId}>
                    <option value="in-cluster" />
                    {(contexts.data?.contexts ?? []).map((name) => (
                      <option key={name} value={name} />
                    ))}
                  </datalist>
                </>
              )}
            </Field>
            <Field
              label="Namespaces (optional)"
              hint="Comma-separated. Empty: every namespace the context may list."
              error={errorFor('namespaces')}
            >
              {(props) => (
                <input
                  {...props}
                  value={values.namespaces}
                  placeholder="payments, web"
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(event) => {
                    update({ namespaces: event.target.value })
                  }}
                  className={inputClass}
                />
              )}
            </Field>
          </>
        ) : aws ? (
          <>
            <Field
              label="AWS profile"
              hint={
                profiles.data?.enabled === false
                  ? 'AWS targets are off on this server (AWS_ENABLED).'
                  : 'A profile in the server’s AWS configuration, or default. Credentials stay on the server.'
              }
              error={errorFor('profile') ?? errorFor('url')}
            >
              {(props) => (
                <>
                  <input
                    {...props}
                    value={values.profile}
                    list={profileListId}
                    placeholder="default"
                    autoComplete="off"
                    spellCheck={false}
                    onChange={(event) => {
                      update({ profile: event.target.value })
                    }}
                    className={inputClass}
                  />
                  <datalist id={profileListId}>
                    {[...new Set(['default', ...(profiles.data?.profiles ?? [])])].map((name) => (
                      <option key={name} value={name} />
                    ))}
                  </datalist>
                </>
              )}
            </Field>
            <Field
              label="Regions (optional)"
              hint="Comma-separated, for Secrets Manager. Empty: the profile’s region."
              error={errorFor('regions')}
            >
              {(props) => (
                <input
                  {...props}
                  value={values.regions}
                  placeholder="us-east-1, eu-west-1"
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(event) => {
                    update({ regions: event.target.value })
                  }}
                  className={inputClass}
                />
              )}
            </Field>
            <Field
              label="S3 buckets (optional)"
              hint="Comma-separated. Empty: every bucket in the account."
              error={errorFor('buckets')}
            >
              {(props) => (
                <input
                  {...props}
                  value={values.buckets}
                  placeholder="app-config, backups"
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(event) => {
                    update({ buckets: event.target.value })
                  }}
                  className={inputClass}
                />
              )}
            </Field>
          </>
        ) : (
          <>
            <Field
              label="Repository URL or path"
              hint="https://…, git@host:org/repo.git, or an absolute local path. Never include tokens."
              error={errorFor('url')}
            >
              {(props) => (
                <input
                  {...props}
                  value={values.url}
                  placeholder="https://github.com/acme/payments-service.git"
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(event) => {
                    update({ url: event.target.value })
                  }}
                  className={inputClass}
                />
              )}
            </Field>
            <Field label="Default branch (optional)" error={errorFor('default_branch')}>
              {(props) => (
                <input
                  {...props}
                  value={values.defaultBranch}
                  placeholder="main"
                  autoComplete="off"
                  onChange={(event) => {
                    update({ defaultBranch: event.target.value })
                  }}
                  className={inputClass}
                />
              )}
            </Field>
          </>
        )}
      </div>

      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}

      <div className="flex gap-2">
        <button type="submit" disabled={mutation.isPending} className={primaryButtonClass}>
          {editing
            ? mutation.isPending
              ? 'Saving…'
              : 'Save changes'
            : mutation.isPending
              ? 'Adding…'
              : 'Add target'}
        </button>
        <button type="button" onClick={onCancel} className={buttonClass}>
          Cancel
        </button>
      </div>
    </form>
  )
}
