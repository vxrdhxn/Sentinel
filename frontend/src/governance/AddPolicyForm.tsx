import { useState, type SyntheticEvent } from 'react'

import { useCreatePolicy } from '../api/queries.ts'
import type { FindingSourceName, PolicyKind, Severity } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { SelectField, TextField } from '../components/Field.tsx'
import { SEVERITY_LABELS } from '../findings/format.ts'
import { POLICY_KINDS, SOURCES } from './format.ts'

const SEVERITIES: Severity[] = ['low', 'medium', 'high', 'critical']

interface AddPolicyFormProps {
  onAdded: (name: string) => void
  onCancel: () => void
}

export function AddPolicyForm({ onAdded, onCancel }: AddPolicyFormProps) {
  const mutation = useCreatePolicy()
  const [name, setName] = useState('')
  const [kind, setKind] = useState<PolicyKind>('remediation_sla')
  const [severity, setSeverity] = useState<Severity>('high')
  const [days, setDays] = useState('7')
  const [across, setAcross] = useState<'sources' | 'targets'>('sources')
  const [sources, setSources] = useState<FindingSourceName[]>([])
  const hasDays = kind === 'remediation_sla' || kind === 'ownership_required'
  const incomplete = name.trim() === '' || (hasDays && days === '')

  function params(): Record<string, unknown> {
    if (kind === 'remediation_sla') return { severity, days: Number(days) }
    if (kind === 'ownership_required') return { days: Number(days) }
    if (kind === 'no_reused_credentials') return { across }
    return {}
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate(
      { name: name.trim(), kind, params: params(), sources, enabled: true },
      {
        onSuccess: (policy) => {
          onAdded(policy.name)
        },
      },
    )
  }

  const nameError = mutation.error?.fieldError('name')
  const daysError = mutation.error?.fieldError('params.days')
  const otherError =
    mutation.error !== null && nameError === undefined && daysError === undefined
      ? mutation.error.message
      : null

  return (
    <form
      noValidate
      aria-label="Add policy"
      onSubmit={submit}
      className="unrolls mb-8 space-y-5 border-y border-fg bg-surface p-5 text-sm"
    >
      <h2 className="text-lg font-semibold tracking-tight">Add a policy</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Name"
          error={nameError}
          autoFocus
          value={name}
          maxLength={100}
          autoComplete="off"
          onChange={(event) => {
            setName(event.target.value)
            mutation.reset()
          }}
        />
        <SelectField
          label="Rule"
          value={kind}
          onChange={(event) => {
            const next = event.target.value as PolicyKind
            setKind(next)
            setDays(next === 'ownership_required' ? '2' : '7')
          }}
        >
          {POLICY_KINDS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </SelectField>
        {kind === 'remediation_sla' && (
          <SelectField
            label="Severity or above"
            value={severity}
            onChange={(event) => {
              setSeverity(event.target.value as Severity)
            }}
          >
            {SEVERITIES.map((item) => (
              <option key={item} value={item}>
                {SEVERITY_LABELS[item]}
              </option>
            ))}
          </SelectField>
        )}
        {hasDays && (
          <TextField
            label={kind === 'remediation_sla' ? 'Fixed within (days)' : 'Owned within (days)'}
            error={daysError}
            type="number"
            min={kind === 'remediation_sla' ? 1 : 0}
            max={365}
            value={days}
            onChange={(event) => {
              setDays(event.target.value)
              mutation.reset()
            }}
          />
        )}
        {kind === 'no_reused_credentials' && (
          <SelectField
            label="Not open in more than one"
            value={across}
            onChange={(event) => {
              setAcross(event.target.value as 'sources' | 'targets')
            }}
          >
            <option value="sources">source (Git, Kubernetes, cloud, CI/CD)</option>
            <option value="targets">target</option>
          </SelectField>
        )}
      </div>

      <fieldset className="space-y-2">
        <legend className="font-medium">Sources (none checked: all)</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {SOURCES.map((item) => (
            <label key={item.value} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={sources.includes(item.value)}
                onChange={(event) => {
                  setSources(
                    event.target.checked
                      ? [...sources, item.value]
                      : sources.filter((value) => value !== item.value),
                  )
                }}
              />
              {item.label}
            </label>
          ))}
        </div>
      </fieldset>

      {otherError !== null && (
        <p role="alert" className="text-danger">
          {otherError}
        </p>
      )}

      <div className="flex gap-2">
        <Button type="submit" variant="primary" disabled={incomplete} loading={mutation.isPending}>
          {mutation.isPending ? 'Adding…' : 'Add policy'}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
