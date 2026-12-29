import { useRef, useState, type SyntheticEvent } from 'react'

import { isApiError, type ApiError } from '../api/errors.ts'
import { acceptInvite } from '../api/queries.ts'
import type { InviteDetails } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { passwordProblem, PASSWORD_MIN_LENGTH } from './passwordRules.ts'
import { useSession } from './session-context.ts'

interface FieldErrors {
  password?: string
  confirm?: string
}

/** Chooses a password for the invited account, creates it in the team and logs in. */
export function JoinForm({ token, invite }: { token: string; invite: InviteDetails }) {
  const { signIn } = useSession()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)
  /** An invitation works once: if only logging in failed, trying again must not use it again. */
  const joined = useRef(false)

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors: FieldErrors = {}
    const problem = passwordProblem(password)
    if (problem !== undefined) errors.password = problem
    if (confirm !== password) errors.confirm = 'The passwords do not match.'
    setFieldErrors(errors)
    setError(null)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      if (!joined.current) await acceptInvite({ token, password })
      joined.current = true
      await signIn(invite.email, password, 'team')
    } catch (caught) {
      setError(isApiError(caught) ? caught : null)
      setSubmitting(false)
    }
  }

  const passwordError = fieldErrors.password ?? error?.fieldError('password')

  return (
    <form noValidate onSubmit={(event) => void submit(event)} className="space-y-4">
      <TextField
        label="Email"
        type="email"
        autoComplete="username"
        value={invite.email}
        readOnly
        hint="The invitation is for this address."
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="new-password"
        value={password}
        hint={
          passwordError === undefined
            ? `At least ${String(PASSWORD_MIN_LENGTH)} characters.`
            : undefined
        }
        error={passwordError}
        onChange={(event) => {
          setPassword(event.target.value)
        }}
      />
      <TextField
        label="Confirm password"
        type="password"
        autoComplete="new-password"
        value={confirm}
        error={fieldErrors.confirm}
        onChange={(event) => {
          setConfirm(event.target.value)
        }}
      />

      {error?.fieldErrors.length === 0 && (
        <p role="alert" className="bg-danger-soft px-3 py-2 text-sm text-danger">
          {error.message}
        </p>
      )}

      <Button type="submit" variant="primary" loading={submitting} className="w-full">
        {submitting ? 'Joining…' : 'Join the team'}
      </Button>
    </form>
  )
}
