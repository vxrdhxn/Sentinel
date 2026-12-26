import { useId, useState, type SyntheticEvent } from 'react'

import type { ApiError } from '../api/errors.ts'
import { useAddFindingNote, useChangeFindingOwner, useChangeFindingStatus } from '../api/queries.ts'
import type { Finding, FindingStatus } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { inputClass, selectClass } from '../components/styles.ts'
import { STATUS_LABELS } from './format.ts'
import { COMMENT_MAX_LENGTH, NOTE_MAX_LENGTH, OWNER_MAX_LENGTH } from './limits.ts'

/** Error from a failed change, including the backend's message for 409 conflicts. */
function ActionError({ error, field }: { error: ApiError | null; field?: string }) {
  if (error === null) return null
  const message = (field !== undefined ? error.fieldError(field) : undefined) ?? error.message
  return (
    <p role="alert" className="mt-2 text-sm text-danger">
      {message}
    </p>
  )
}

function Success({ message }: { message: string | null }) {
  return (
    <p role="status" aria-live="polite" className="mt-2 text-sm text-muted">
      {message}
    </p>
  )
}

export function StatusForm({ finding }: { finding: Finding }) {
  const mutation = useChangeFindingStatus(finding.id)
  const [status, setStatus] = useState<FindingStatus | ''>('')
  const [comment, setComment] = useState('')
  const [success, setSuccess] = useState<string | null>(null)
  const commentId = useId()
  const options = finding.allowed_transitions

  if (options.length === 0) {
    return (
      <PageSection title="Status">
        <p className="text-sm text-muted">
          {STATUS_LABELS[finding.status]} is a final status; no further changes are possible.
        </p>
        <Success message={success} />
      </PageSection>
    )
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    if (status === '') return
    setSuccess(null)
    const trimmed = comment.trim()
    mutation.mutate(
      { status, comment: trimmed === '' ? null : trimmed },
      {
        onSuccess: (updated) => {
          setStatus('')
          setComment('')
          setSuccess(`Status changed to ${STATUS_LABELS[updated.status]}.`)
        },
      },
    )
  }

  return (
    <PageSection title="Status">
      <form onSubmit={submit} className="space-y-3">
        <label className="flex flex-col gap-1 text-sm">
          New status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as FindingStatus | '')
            }}
            className={selectClass}
          >
            <option value="">Choose a status…</option>
            {options.map((option) => (
              <option key={option} value={option}>
                {STATUS_LABELS[option]}
              </option>
            ))}
          </select>
        </label>
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor={commentId}>Comment (optional)</label>
          <textarea
            id={commentId}
            value={comment}
            maxLength={COMMENT_MAX_LENGTH}
            rows={2}
            onChange={(event) => {
              setComment(event.target.value)
            }}
            className={inputClass}
          />
        </div>
        <Button
          type="submit"
          variant="primary"
          disabled={status === ''}
          loading={mutation.isPending}
        >
          {mutation.isPending ? 'Updating…' : 'Update status'}
        </Button>
        <ActionError error={mutation.error} field="status" />
        <Success message={success} />
      </form>
    </PageSection>
  )
}

export function OwnerForm({ finding }: { finding: Finding }) {
  const mutation = useChangeFindingOwner(finding.id)
  const [draft, setDraft] = useState(finding.owner ?? '')
  const [success, setSuccess] = useState<string | null>(null)
  const unchanged = draft.trim() === (finding.owner ?? '')

  function save(owner: string | null) {
    setSuccess(null)
    mutation.mutate(
      { owner },
      {
        onSuccess: (updated) => {
          setDraft(updated.owner ?? '')
          setSuccess(updated.owner === null ? 'Owner cleared.' : `Owner set to ${updated.owner}.`)
        },
      },
    )
  }

  return (
    <PageSection title="Owner">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          const owner = draft.trim()
          save(owner === '' ? null : owner)
        }}
        className="space-y-3"
      >
        <label className="flex flex-col gap-1 text-sm">
          Owner
          <input
            value={draft}
            maxLength={OWNER_MAX_LENGTH}
            placeholder="Team or person responsible"
            onChange={(event) => {
              setDraft(event.target.value)
            }}
            className={inputClass}
          />
        </label>
        <div className="flex gap-2">
          <Button type="submit" variant="primary" disabled={unchanged} loading={mutation.isPending}>
            Save owner
          </Button>
          {finding.owner !== null && (
            <Button
              disabled={mutation.isPending}
              onClick={() => {
                save(null)
              }}
            >
              Clear owner
            </Button>
          )}
        </div>
        <ActionError error={mutation.error} field="owner" />
        <Success message={success} />
      </form>
    </PageSection>
  )
}

export function NoteForm({ finding }: { finding: Finding }) {
  const mutation = useAddFindingNote(finding.id)
  const [note, setNote] = useState('')
  const [success, setSuccess] = useState<string | null>(null)
  const noteId = useId()

  return (
    <PageSection title="Remediation notes">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          setSuccess(null)
          mutation.mutate(
            { note: note.trim() },
            {
              onSuccess: () => {
                setNote('')
                setSuccess('Note added.')
              },
            },
          )
        }}
        className="space-y-3"
      >
        <div className="flex flex-col gap-1 text-sm">
          <label htmlFor={noteId}>Add a note</label>
          <textarea
            id={noteId}
            value={note}
            maxLength={NOTE_MAX_LENGTH}
            rows={3}
            placeholder="What was done or is planned to remediate this finding"
            onChange={(event) => {
              setNote(event.target.value)
            }}
            className={inputClass}
          />
          <span className="self-end text-xs text-muted">
            {note.length}/{NOTE_MAX_LENGTH}
          </span>
        </div>
        <Button
          type="submit"
          variant="primary"
          disabled={note.trim() === ''}
          loading={mutation.isPending}
        >
          Add note
        </Button>
        <ActionError error={mutation.error} field="note" />
        <Success message={success} />
      </form>
    </PageSection>
  )
}
