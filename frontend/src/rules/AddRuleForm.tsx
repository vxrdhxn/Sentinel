import { useState, type SyntheticEvent } from 'react'

import type { ApiError } from '../api/errors.ts'
import { useCreateRule } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { entropyError, parseEntropy, splitKeywords } from './format.ts'

interface RuleFormValues {
  id: string
  description: string
  regex: string
  keywords: string
  entropy: string
}

const EMPTY: RuleFormValues = { id: '', description: '', regex: '', keywords: '', entropy: '' }

interface RuleField {
  key: keyof RuleFormValues
  label: string
  hint?: string
  placeholder: string
}

const FIELDS: RuleField[] = [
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

function serverError(error: ApiError | null, field: string): string | undefined {
  if (error === null) return undefined
  if (field === 'id' && error.kind === 'conflict') return 'A rule with this ID already exists.'
  return error.fieldError(field)
}

interface AddRuleFormProps {
  onAdded: (ruleId: string) => void
  onCancel: () => void
}

export function AddRuleForm({ onAdded, onCancel }: AddRuleFormProps) {
  const mutation = useCreateRule()
  const [values, setValues] = useState<RuleFormValues>(EMPTY)
  const [submitted, setSubmitted] = useState(false)
  // After the first submit, this updates as the user types.
  const badEntropy = submitted ? entropyError(values.entropy) : undefined

  function update(changes: Partial<RuleFormValues>) {
    setValues((current) => ({ ...current, ...changes }))
    if (mutation.error !== null) mutation.reset()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    setSubmitted(true)
    if (entropyError(values.entropy) !== undefined) return
    mutation.mutate(
      {
        id: values.id.trim(),
        description: values.description.trim(),
        regex: values.regex,
        keywords: splitKeywords(values.keywords),
        entropy: parseEntropy(values.entropy),
        enabled: true,
      },
      {
        onSuccess: (rule) => {
          onAdded(rule.id)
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

  return (
    <form
      noValidate
      aria-label="Add rule"
      onSubmit={submit}
      className="rule-form unrolls mb-8 space-y-5 border-y border-fg bg-surface p-5"
    >
      <h2 className="text-lg font-semibold tracking-tight">Add a detection rule</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        {FIELDS.map(({ key, label, hint, placeholder }) => (
          <TextField
            key={key}
            name={key}
            label={label}
            hint={hint}
            error={(key === 'entropy' ? badEntropy : undefined) ?? serverError(mutation.error, key)}
            autoFocus={key === 'id'}
            inputMode={key === 'entropy' ? 'decimal' : undefined}
            value={values[key]}
            placeholder={placeholder}
            autoComplete="off"
            spellCheck={false}
            onChange={(event) => {
              update({ [key]: event.target.value })
            }}
          />
        ))}
      </div>
      {otherError !== null && (
        <p role="alert" className="text-sm text-danger">
          {otherError}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" variant="primary" loading={mutation.isPending}>
          {mutation.isPending ? 'Adding…' : 'Add rule'}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
