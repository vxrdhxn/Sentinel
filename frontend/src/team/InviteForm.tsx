import { useState, type SyntheticEvent } from 'react'

import { useCreateInvite } from '../api/queries.ts'
import type { InviteCreated, Role } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { SelectField, TextField } from '../components/Field.tsx'
import { ROLE_HINTS, ROLE_OPTIONS } from './roles.ts'

interface InviteFormProps {
  onCreated: (created: InviteCreated) => void
  onCancel: () => void
}

/** Invites one person: their email address and the role they start with. */
export function InviteForm({ onCreated, onCancel }: InviteFormProps) {
  const mutation = useCreateInvite()
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<Role>('viewer')

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    mutation.mutate({ email: email.trim(), role }, { onSuccess: onCreated })
  }

  const emailError = mutation.error?.fieldError('email')
  const otherError =
    mutation.error !== null && emailError === undefined ? mutation.error.message : null

  return (
    <form
      noValidate
      aria-label="Invite someone"
      onSubmit={submit}
      className="unrolls mb-8 space-y-5 border-y border-fg bg-surface p-5"
    >
      <h2 className="text-lg font-semibold tracking-tight">Invite someone</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          name="email"
          type="email"
          label="Email"
          hint="Only this address can use the invitation. Inviting it again replaces the old link."
          error={emailError}
          autoFocus
          value={email}
          placeholder="sam@example.com"
          autoComplete="off"
          onChange={(event) => {
            setEmail(event.target.value)
            if (mutation.error !== null) mutation.reset()
          }}
        />
        <SelectField
          name="role"
          label="Role"
          hint={ROLE_HINTS[role]}
          value={role}
          onChange={(event) => {
            setRole(event.target.value as Role)
          }}
        >
          {ROLE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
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
          {mutation.isPending ? 'Creating…' : 'Create invitation'}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
