import { Fragment, useEffect, useState, type ReactNode } from 'react'

import { useCheckAws, useCheckCluster, useDeleteTarget, useTargets } from '../api/queries.ts'
import type { RepositoryTarget } from '../api/types.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { buttonClass, dangerButtonClass, primaryButtonClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'
import { AddTargetForm } from '../targets/AddTargetForm.tsx'
import { PROVIDER_LABELS } from '../targets/validation.ts'

const LINK_CLASS =
  'text-accent hover:underline focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none'

const ACTION_BUTTON_CLASS = `${LINK_CLASS} cursor-pointer`

function DeleteTargetRow({
  target,
  onDone,
}: {
  target: RepositoryTarget
  onDone: (deleted: boolean) => void
}) {
  const mutation = useDeleteTarget()
  return (
    <tr>
      <td colSpan={5} className="bg-danger-soft px-4 py-3">
        <div role="alertdialog" aria-label={`Delete ${target.id}`} className="space-y-2 text-sm">
          <p>
            Delete <span className="font-medium">{target.id}</span>? Its scan history is removed.
            Its findings are kept, but no longer linked to a target.
          </p>
          {mutation.error !== null && (
            <p role="alert" className="text-danger">
              {mutation.error.message}
            </p>
          )}
          <div className="flex gap-2">
            <button
              type="button"
              className={dangerButtonClass}
              disabled={mutation.isPending}
              onClick={() => {
                mutation.mutate(target.id, {
                  onSuccess: () => {
                    onDone(true)
                  },
                })
              }}
            >
              {mutation.isPending ? 'Deleting…' : 'Delete target'}
            </button>
            <button
              type="button"
              className={buttonClass}
              onClick={() => {
                onDone(false)
              }}
            >
              Keep target
            </button>
          </div>
        </div>
      </td>
    </tr>
  )
}

interface TargetsTableProps {
  targets: RepositoryTarget[]
  onEdit: (target: RepositoryTarget) => void
  onDeleted: (targetId: string) => void
}

/** Connects to a cluster target and shows what a scan would cover. */
function ClusterCheckRow({ targetId }: { targetId: string }) {
  const check = useCheckCluster()
  const { mutate } = check
  useEffect(() => {
    mutate(targetId)
  }, [mutate, targetId])

  let content: ReactNode = 'Connecting…'
  if (check.isError) content = <span className="text-danger">{check.error.message}</span>
  else if (check.data?.ok === false) {
    content = <span className="text-danger">Could not connect: {check.data.error}</span>
  } else if (check.data?.ok === true) {
    const shown = check.data.namespaces.join(', ')
    const more = check.data.namespace_count - check.data.namespaces.length
    content = (
      <>
        Connected to Kubernetes {check.data.server_version}. A scan covers{' '}
        {check.data.namespace_count} namespace{check.data.namespace_count === 1 ? '' : 's'}:{' '}
        <span className="font-mono">{shown}</span>
        {more > 0 && ` and ${String(more)} more`}.
      </>
    )
  }
  return (
    <tr>
      <td colSpan={5} className="bg-surface-muted px-4 py-3 text-sm" role="status">
        {content}
      </td>
    </tr>
  )
}

/** Signs in to an AWS target's account and shows what a scan could read. */
function AwsCheckRow({ targetId }: { targetId: string }) {
  const check = useCheckAws()
  const { mutate } = check
  useEffect(() => {
    mutate(targetId)
  }, [mutate, targetId])

  let content: ReactNode = 'Connecting…'
  if (check.isError) content = <span className="text-danger">{check.error.message}</span>
  else if (check.data?.ok === false) {
    content = <span className="text-danger">Could not connect: {check.data.error}</span>
  } else if (check.data?.ok === true) {
    const { account, arn, bucket_count: buckets, services } = check.data
    const readable = services.filter((item) => item.ok).map((item) => item.name)
    const denied = services.filter((item) => !item.ok).map((item) => item.name)
    content = (
      <>
        Connected to AWS account {account} as <span className="font-mono break-all">{arn}</span>.{' '}
        {readable.length > 0 && `A scan reads ${readable.join(', ')}`}
        {readable.includes('S3') && ` (${String(buckets)} bucket${buckets === 1 ? '' : 's'})`}
        {readable.length > 0 && '. '}
        {denied.length > 0 && (
          <span className="text-danger">No permission to read {denied.join(', ')}.</span>
        )}
      </>
    )
  }
  return (
    <tr>
      <td colSpan={5} className="bg-surface-muted px-4 py-3 text-sm" role="status">
        {content}
      </td>
    </tr>
  )
}

function TargetsTable({ targets, onEdit, onDeleted }: TargetsTableProps) {
  const [deleting, setDeleting] = useState<string | null>(null)
  const [checking, setChecking] = useState<string | null>(null)
  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="min-w-full divide-y divide-border text-sm">
        <caption className="sr-only">Targets</caption>
        <thead className="bg-surface-muted text-left text-xs font-medium tracking-wide text-muted uppercase">
          <tr>
            <th scope="col" className="px-4 py-3">
              ID
            </th>
            <th scope="col" className="px-4 py-3">
              Provider
            </th>
            <th scope="col" className="px-4 py-3">
              Location
            </th>
            <th scope="col" className="px-4 py-3">
              Default branch
            </th>
            <th scope="col" className="px-4 py-3">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {targets.map((target) => (
            <Fragment key={target.id}>
              <tr>
                <th scope="row" className="px-4 py-3 text-left font-medium whitespace-nowrap">
                  {target.id}
                </th>
                <td className="px-4 py-3 whitespace-nowrap">{PROVIDER_LABELS[target.provider]}</td>
                <td className="max-w-md px-4 py-3 font-mono break-all">{target.url}</td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {target.default_branch ?? <span className="text-muted">—</span>}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <div className="flex justify-end gap-3">
                    <Link
                      to={`/findings?target=${encodeURIComponent(target.id)}`}
                      className={LINK_CLASS}
                      aria-label={`Findings for ${target.id}`}
                    >
                      Findings
                    </Link>
                    <Link
                      to={`/scans?target=${encodeURIComponent(target.id)}`}
                      className={LINK_CLASS}
                      aria-label={`Start a scan of ${target.id}`}
                    >
                      Start scan
                    </Link>
                    {(target.provider === 'kubernetes' || target.provider === 'aws') && (
                      <button
                        type="button"
                        className={ACTION_BUTTON_CLASS}
                        aria-label={`Check connection to ${target.id}`}
                        onClick={() => {
                          setChecking(checking === target.id ? null : target.id)
                        }}
                      >
                        Check connection
                      </button>
                    )}
                    <button
                      type="button"
                      className={ACTION_BUTTON_CLASS}
                      aria-label={`Edit ${target.id}`}
                      onClick={() => {
                        onEdit(target)
                      }}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className={`${ACTION_BUTTON_CLASS} text-danger`}
                      aria-label={`Delete ${target.id}`}
                      onClick={() => {
                        setDeleting(target.id)
                      }}
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
              {checking === target.id &&
                (target.provider === 'aws' ? (
                  <AwsCheckRow targetId={target.id} />
                ) : (
                  <ClusterCheckRow targetId={target.id} />
                ))}
              {deleting === target.id && (
                <DeleteTargetRow
                  target={target}
                  onDone={(deleted) => {
                    setDeleting(null)
                    if (deleted) onDeleted(target.id)
                  }}
                />
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function TargetsPage() {
  const targets = useTargets()
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<RepositoryTarget | null>(null)
  const [created, setCreated] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  function openForm() {
    setCreated(null)
    setNotice(null)
    setEditing(null)
    setAdding(true)
  }

  const addButton = !adding && (
    <button type="button" onClick={openForm} className={primaryButtonClass}>
      Add target
    </button>
  )

  return (
    <>
      <PageHeader
        title="Targets"
        description="Repositories that Sentinel can scan."
        actions={addButton || undefined}
      />

      {editing !== null && (
        <AddTargetForm
          key={editing.id}
          target={editing}
          onCreated={(target) => {
            setEditing(null)
            setNotice(`Saved ${target.id}.`)
          }}
          onCancel={() => {
            setEditing(null)
          }}
        />
      )}

      {adding && (
        <AddTargetForm
          onCreated={(target) => {
            setAdding(false)
            setCreated(target.id)
          }}
          onCancel={() => {
            setAdding(false)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
        {created !== null && (
          <>
            Added <span className="font-medium text-fg">{created}</span>.{' '}
            <Link to={`/scans?target=${encodeURIComponent(created)}`} className={LINK_CLASS}>
              Start a scan
            </Link>
          </>
        )}
      </p>

      {targets.isPending ? (
        <LoadingState label="Loading targets…" />
      ) : targets.isError ? (
        <ErrorState
          title="Could not load targets"
          message={targets.error.message}
          onRetry={() => {
            void targets.refetch()
          }}
        />
      ) : targets.data.items.length === 0 ? (
        <EmptyState
          title="No targets yet"
          description="Add a repository so Sentinel can scan it for exposed secrets."
          action={
            adding ? undefined : (
              <button type="button" onClick={openForm} className={buttonClass}>
                Add your first target
              </button>
            )
          }
        />
      ) : (
        <TargetsTable
          targets={targets.data.items}
          onEdit={(target) => {
            setAdding(false)
            setCreated(null)
            setNotice(null)
            setEditing(target)
          }}
          onDeleted={(targetId) => {
            if (editing?.id === targetId) setEditing(null)
            setCreated(null)
            setNotice(`Deleted ${targetId}.`)
          }}
        />
      )}
    </>
  )
}
