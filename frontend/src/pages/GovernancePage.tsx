import { useState, type SyntheticEvent } from 'react'

import {
  useAddRecommendedPolicies,
  useCreatePolicy,
  useDeletePolicy,
  useGovernancePolicies,
  useGovernanceReport,
  useUpdatePolicy,
} from '../api/queries.ts'
import type {
  FindingSourceName,
  GovernancePolicy,
  PolicyKind,
  PolicyReport,
  Severity,
} from '../api/types.ts'
import { useSession } from '../auth/session-context.ts'
import { SeverityBadge } from '../components/Badge.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass, inputClass, primaryButtonClass, selectClass } from '../components/styles.ts'
import { formatLocation, SEVERITY_LABELS } from '../findings/format.ts'
import { Link } from '../navigation/links.tsx'

const SOURCES: { value: FindingSourceName; label: string }[] = [
  { value: 'git', label: 'Git' },
  { value: 'kubernetes', label: 'Kubernetes' },
  { value: 'cloud', label: 'Cloud' },
  { value: 'cicd', label: 'CI/CD' },
]
const SOURCE_LABELS: Record<string, string> = Object.fromEntries(
  SOURCES.map((item) => [item.value, item.label]),
)

const KINDS: { value: PolicyKind; label: string }[] = [
  { value: 'remediation_sla', label: 'Remediation deadline' },
  { value: 'ownership_required', label: 'Ownership required' },
  { value: 'no_active_credentials', label: 'No live credentials' },
  { value: 'no_reused_credentials', label: 'No reused secrets' },
]
const SEVERITIES: Severity[] = ['low', 'medium', 'high', 'critical']

const LINK_BUTTON =
  'cursor-pointer text-accent hover:underline focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none disabled:opacity-50'

function AddPolicyForm({ onDone }: { onDone: () => void }) {
  const mutation = useCreatePolicy()
  const [name, setName] = useState('')
  const [kind, setKind] = useState<PolicyKind>('remediation_sla')
  const [severity, setSeverity] = useState<Severity>('high')
  const [days, setDays] = useState('7')
  const [across, setAcross] = useState<'sources' | 'targets'>('sources')
  const [sources, setSources] = useState<FindingSourceName[]>([])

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
      { onSuccess: onDone },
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
      className="mb-6 space-y-4 rounded-lg border border-border bg-surface p-4 text-sm"
    >
      <h2 className="font-semibold">Add a policy</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <label htmlFor="policy-name" className="font-medium">
            Name
          </label>
          <input
            id="policy-name"
            value={name}
            maxLength={100}
            autoComplete="off"
            onChange={(event) => {
              setName(event.target.value)
              mutation.reset()
            }}
            className={inputClass}
          />
          {nameError !== undefined && <p className="text-danger">{nameError}</p>}
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="policy-kind" className="font-medium">
            Rule
          </label>
          <select
            id="policy-kind"
            value={kind}
            onChange={(event) => {
              const next = event.target.value as PolicyKind
              setKind(next)
              setDays(next === 'ownership_required' ? '2' : '7')
            }}
            className={`${selectClass} w-full`}
          >
            {KINDS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
        {kind === 'remediation_sla' && (
          <div className="flex flex-col gap-1">
            <label htmlFor="policy-severity" className="font-medium">
              Severity or above
            </label>
            <select
              id="policy-severity"
              value={severity}
              onChange={(event) => {
                setSeverity(event.target.value as Severity)
              }}
              className={`${selectClass} w-full`}
            >
              {SEVERITIES.map((item) => (
                <option key={item} value={item}>
                  {SEVERITY_LABELS[item]}
                </option>
              ))}
            </select>
          </div>
        )}
        {(kind === 'remediation_sla' || kind === 'ownership_required') && (
          <div className="flex flex-col gap-1">
            <label htmlFor="policy-days" className="font-medium">
              {kind === 'remediation_sla' ? 'Fixed within (days)' : 'Owned within (days)'}
            </label>
            <input
              id="policy-days"
              type="number"
              min={kind === 'remediation_sla' ? 1 : 0}
              max={365}
              value={days}
              onChange={(event) => {
                setDays(event.target.value)
                mutation.reset()
              }}
              className={inputClass}
            />
            {daysError !== undefined && <p className="text-danger">{daysError}</p>}
          </div>
        )}
        {kind === 'no_reused_credentials' && (
          <div className="flex flex-col gap-1">
            <label htmlFor="policy-across" className="font-medium">
              Not open in more than one
            </label>
            <select
              id="policy-across"
              value={across}
              onChange={(event) => {
                setAcross(event.target.value as 'sources' | 'targets')
              }}
              className={`${selectClass} w-full`}
            >
              <option value="sources">source (Git, Kubernetes, cloud, CI/CD)</option>
              <option value="targets">target</option>
            </select>
          </div>
        )}
      </div>
      <fieldset className="space-y-1">
        <legend className="font-medium">Sources (none checked: all)</legend>
        <div className="flex flex-wrap gap-4">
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
        <button
          type="submit"
          disabled={mutation.isPending || name.trim() === ''}
          className={primaryButtonClass}
        >
          {mutation.isPending ? 'Adding…' : 'Add policy'}
        </button>
        <button type="button" className={buttonClass} onClick={onDone}>
          Cancel
        </button>
      </div>
    </form>
  )
}

function PolicyActions({ policy }: { policy: GovernancePolicy }) {
  const update = useUpdatePolicy()
  const remove = useDeletePolicy()
  return (
    <div className="flex gap-3 text-sm">
      <button
        type="button"
        className={LINK_BUTTON}
        disabled={update.isPending}
        aria-label={`${policy.enabled ? 'Disable' : 'Enable'} ${policy.name}`}
        onClick={() => {
          update.mutate({ id: policy.id, body: { enabled: !policy.enabled } })
        }}
      >
        {policy.enabled ? 'Disable' : 'Enable'}
      </button>
      <button
        type="button"
        className={`${LINK_BUTTON} text-danger`}
        disabled={remove.isPending}
        aria-label={`Delete ${policy.name}`}
        onClick={() => {
          remove.mutate(policy.id)
        }}
      >
        Delete
      </button>
    </div>
  )
}

function PolicyCard({ report, admin }: { report: PolicyReport; admin: boolean }) {
  const { policy } = report
  return (
    <section
      aria-label={policy.name}
      className="space-y-3 rounded-lg border border-border bg-surface p-4 text-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold">{policy.name}</h2>
          <p className="text-muted">{policy.description}</p>
          <p className="mt-1 text-xs text-muted">
            {policy.sources.length === 0
              ? 'All sources'
              : policy.sources.map((source) => SOURCE_LABELS[source] ?? source).join(', ')}
          </p>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
            report.compliant ? 'bg-accent-soft text-accent' : 'bg-danger-soft text-danger'
          }`}
        >
          {report.compliant
            ? 'Met'
            : `${String(report.violations)} violation${report.violations === 1 ? '' : 's'}`}
        </span>
      </div>
      <ul aria-label={`${policy.name} by source`} className="flex flex-wrap gap-2">
        {report.by_source.map((item) => (
          <li key={item.source} className="rounded-md bg-surface-muted px-2 py-1 text-xs">
            {SOURCE_LABELS[item.source] ?? item.source}: {item.violations} of {item.in_scope} open
          </li>
        ))}
        {report.by_source.length === 0 && (
          <li className="text-xs text-muted">No open findings in scope.</li>
        )}
      </ul>
      {report.sample.length > 0 && (
        <ul aria-label={`${policy.name} violations`} className="space-y-1">
          {report.sample.map((finding) => (
            <li key={finding.id} className="flex flex-wrap items-center gap-2">
              <SeverityBadge severity={finding.severity} />
              <Link
                to={`/findings/${finding.id}`}
                className="font-mono break-all text-accent hover:underline"
              >
                {finding.repository}: {formatLocation(finding)}
              </Link>
              <span className="text-xs text-muted">
                {SOURCE_LABELS[finding.source] ?? finding.source}
                {finding.owner === null ? ', unowned' : `, ${finding.owner}`}
              </span>
            </li>
          ))}
          {report.violations > report.sample.length && (
            <li className="text-xs text-muted">
              and {report.violations - report.sample.length} more
            </li>
          )}
        </ul>
      )}
      {admin && <PolicyActions policy={policy} />}
    </section>
  )
}

function DisabledPolicies() {
  const policies = useGovernancePolicies()
  const disabled = (policies.data?.items ?? []).filter((policy) => !policy.enabled)
  if (disabled.length === 0) return null
  return (
    <section aria-label="Disabled policies" className="mt-8 space-y-2 text-sm">
      <h2 className="font-semibold">Disabled policies</h2>
      <ul className="space-y-2">
        {disabled.map((policy) => (
          <li
            key={policy.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface px-4 py-2"
          >
            <span>
              <span className="font-medium">{policy.name}</span>{' '}
              <span className="text-muted">{policy.description}</span>
            </span>
            <PolicyActions policy={policy} />
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Governance: policies every source's findings must meet, and where they fall short. */
export function GovernancePage() {
  const { user } = useSession()
  const admin = user?.role === 'admin'
  const report = useGovernanceReport()
  const recommended = useAddRecommendedPolicies()
  const [adding, setAdding] = useState(false)

  const summary =
    report.data === undefined || report.data.policy_count === 0
      ? 'Policies that findings from Git, Kubernetes and cloud sources must meet.'
      : `${String(report.data.compliant_count)} of ${String(report.data.policy_count)} policies met.`

  return (
    <>
      <PageHeader
        title="Governance"
        description={summary}
        actions={
          admin && !adding ? (
            <button
              type="button"
              className={primaryButtonClass}
              onClick={() => {
                setAdding(true)
              }}
            >
              Add policy
            </button>
          ) : undefined
        }
      />
      {adding && (
        <AddPolicyForm
          onDone={() => {
            setAdding(false)
          }}
        />
      )}
      {report.isPending ? (
        <LoadingState label="Evaluating policies…" />
      ) : report.isError ? (
        <ErrorState
          title="Could not evaluate the policies"
          message={report.error.message}
          onRetry={() => {
            void report.refetch()
          }}
        />
      ) : report.data.policies.length === 0 ? (
        <EmptyState
          title="No policies"
          description={
            admin
              ? 'Start with the recommended policies: remediation deadlines, ownership, no live credentials and no secret reused across sources.'
              : 'An admin has not set up any governance policies yet.'
          }
          action={
            admin ? (
              <button
                type="button"
                className={primaryButtonClass}
                disabled={recommended.isPending}
                onClick={() => {
                  recommended.mutate(undefined)
                }}
              >
                Add recommended policies
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="space-y-4">
          {report.data.policies.map((item) => (
            <PolicyCard key={item.policy.id} report={item} admin={admin} />
          ))}
        </div>
      )}
      {admin && <DisabledPolicies />}
    </>
  )
}
