import { useState, type SyntheticEvent } from 'react'

import type { ApiError } from '../api/errors.ts'
import { useCreateRule, useDeleteRule, useRules, useUpdateRule } from '../api/queries.ts'
import type { DetectionRule } from '../api/types.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass, inputClass, primaryButtonClass } from '../components/styles.ts'

const LINK_BUTTON =
  'cursor-pointer text-accent hover:underline focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none'

interface RuleFormValues {
  id: string
  description: string
  regex: string
  keywords: string
  entropy: string
}

const EMPTY: RuleFormValues = { id: '', description: '', regex: '', keywords: '', entropy: '' }

function fieldError(error: ApiError | null, field: string): string | undefined {
  if (error === null) return undefined
  if (field === 'id' && error.kind === 'conflict') return 'A rule with this ID already exists.'
  return error.fieldError(field)
}

function AddRuleForm({ onDone }: { onDone: (created: string | null) => void }) {
  const mutation = useCreateRule()
  const [values, setValues] = useState<RuleFormValues>(EMPTY)

  function update(changes: Partial<RuleFormValues>) {
    setValues((current) => ({ ...current, ...changes }))
    if (mutation.error !== null) mutation.reset()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const entropy = values.entropy.trim()
    mutation.mutate(
      {
        id: values.id.trim(),
        description: values.description.trim(),
        regex: values.regex,
        keywords: values.keywords
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean),
        entropy: entropy === '' ? null : Number(entropy),
        enabled: true,
      },
      {
        onSuccess: (rule) => {
          onDone(rule.id)
        },
      },
    )
  }

  const otherError =
    mutation.error !== null &&
    mutation.error.kind !== 'conflict' &&
    mutation.error.fieldErrors.length === 0
      ? mutation.error.message
      : null

  const fields: {
    key: keyof RuleFormValues
    label: string
    hint?: string
    placeholder?: string
  }[] = [
    {
      key: 'id',
      label: 'ID',
      hint: 'Lowercase letters, digits and "-".',
      placeholder: 'acme-api-token',
    },
    { key: 'description', label: 'Description', placeholder: 'ACME internal API token' },
    {
      key: 'regex',
      label: 'Regular expression',
      hint: 'Go RE2 syntax: no lookarounds or backreferences.',
      placeholder: 'acme_live_[A-Za-z0-9]{24}',
    },
    {
      key: 'keywords',
      label: 'Keywords (optional)',
      hint: 'Comma-separated. Gitleaks only checks text containing one, which keeps scans fast.',
      placeholder: 'acme_live_',
    },
    {
      key: 'entropy',
      label: 'Minimum entropy (optional)',
      hint: 'Bits per character, 0 to 8. Filters out low-randomness matches.',
      placeholder: '3.5',
    },
  ]

  return (
    <form
      noValidate
      aria-label="Add rule"
      onSubmit={submit}
      className="mb-6 space-y-4 rounded-lg border border-border bg-surface p-4"
    >
      <h2 className="text-sm font-semibold">Add a detection rule</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map(({ key, label, hint, placeholder }) => {
          const id = `rule-${key}`
          const error = fieldError(mutation.error, key)
          return (
            <div key={key} className="flex flex-col gap-1 text-sm">
              <label htmlFor={id} className="font-medium">
                {label}
              </label>
              <input
                id={id}
                value={values[key]}
                placeholder={placeholder}
                autoComplete="off"
                spellCheck={false}
                aria-invalid={error !== undefined}
                onChange={(event) => {
                  update({ [key]: event.target.value })
                }}
                className={`${inputClass} ${key === 'regex' ? 'font-mono' : ''}`}
              />
              {hint !== undefined && <p className="text-xs text-muted">{hint}</p>}
              {error !== undefined && <p className="text-danger">{error}</p>}
            </div>
          )
        })}
      </div>
      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={mutation.isPending} className={primaryButtonClass}>
          {mutation.isPending ? 'Adding…' : 'Add rule'}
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

function RuleRow({ rule }: { rule: DetectionRule }) {
  const toggle = useUpdateRule(rule.id)
  const remove = useDeleteRule()
  const error = toggle.error ?? remove.error
  return (
    <tr>
      <th scope="row" className="px-4 py-3 text-left font-medium whitespace-nowrap">
        {rule.id}
      </th>
      <td className="px-4 py-3">{rule.description}</td>
      <td className="max-w-xs px-4 py-3 font-mono break-all">{rule.regex}</td>
      <td className="px-4 py-3 whitespace-nowrap">{rule.enabled ? 'Enabled' : 'Disabled'}</td>
      <td className="px-4 py-3 whitespace-nowrap">
        <div className="flex justify-end gap-3">
          <button
            type="button"
            className={LINK_BUTTON}
            disabled={toggle.isPending}
            aria-label={`${rule.enabled ? 'Disable' : 'Enable'} ${rule.id}`}
            onClick={() => {
              toggle.mutate({ enabled: !rule.enabled })
            }}
          >
            {rule.enabled ? 'Disable' : 'Enable'}
          </button>
          <button
            type="button"
            className={`${LINK_BUTTON} text-danger`}
            disabled={remove.isPending}
            aria-label={`Delete ${rule.id}`}
            onClick={() => {
              remove.mutate(rule.id)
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

/** Custom detection rules (#136): run in every scan next to Gitleaks' built-in rules. */
export function RulesPage() {
  const rules = useRules()
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="Detection rules"
        description="Your own patterns, checked in every scan alongside Gitleaks' built-in rules."
        actions={
          adding ? undefined : (
            <button
              type="button"
              className={primaryButtonClass}
              onClick={() => {
                setNotice(null)
                setAdding(true)
              }}
            >
              Add rule
            </button>
          )
        }
      />

      {adding && (
        <AddRuleForm
          onDone={(created) => {
            setAdding(false)
            if (created !== null)
              setNotice(`Added ${created}. It applies to scans started from now on.`)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>

      {rules.isPending ? (
        <LoadingState label="Loading rules…" />
      ) : rules.isError ? (
        <ErrorState
          title="Could not load rules"
          message={rules.error.message}
          onRetry={() => {
            void rules.refetch()
          }}
        />
      ) : rules.data.items.length === 0 ? (
        <EmptyState
          title="No custom rules"
          description="Scans use Gitleaks' built-in rules. Add a rule for secrets they do not know, such as internal token formats."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="min-w-full divide-y divide-border text-sm">
            <caption className="sr-only">Detection rules</caption>
            <thead className="bg-surface-muted text-left text-xs font-medium tracking-wide text-muted uppercase">
              <tr>
                <th scope="col" className="px-4 py-3">
                  ID
                </th>
                <th scope="col" className="px-4 py-3">
                  Description
                </th>
                <th scope="col" className="px-4 py-3">
                  Pattern
                </th>
                <th scope="col" className="px-4 py-3">
                  State
                </th>
                <th scope="col" className="px-4 py-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rules.data.items.map((rule) => (
                <RuleRow key={rule.id} rule={rule} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
