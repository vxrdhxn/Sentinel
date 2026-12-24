import { useState, type SyntheticEvent } from 'react'

import { isApiError, type ApiError } from '../api/errors.ts'
import { registerAccount } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from './passwordRules.ts'
import { useSession } from './session-context.ts'

interface FieldErrors {
  email?: string
  password?: string
  confirm?: string
}

function validate(email: string, password: string, confirm: string): FieldErrors {
  const errors: FieldErrors = {}
  const trimmed = email.trim()
  if (trimmed === '') errors.email = 'Enter your email address.'
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed))
    errors.email = 'Enter a valid email address.'
  if (password.length < PASSWORD_MIN_LENGTH)
    errors.password = `Use at least ${String(PASSWORD_MIN_LENGTH)} characters.`
  else if (password.length > PASSWORD_MAX_LENGTH)
    errors.password = `Use at most ${String(PASSWORD_MAX_LENGTH)} characters.`
  if (confirm !== password) errors.confirm = 'The passwords do not match.'
  return errors
}

/** Creates an account and signs it in. The page that shows this form decides where to go next. */
export function RegisterForm() {
  const { signIn } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors = validate(email, password, confirm)
    setFieldErrors(errors)
    setError(null)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      await registerAccount({ email: email.trim(), password })
      await signIn(email.trim(), password)
    } catch (caught) {
      setError(isApiError(caught) ? caught : null)
      setSubmitting(false)
    }
  }

  const emailTaken =
    error?.kind === 'conflict' ? 'An account with this email already exists.' : undefined
  const showFormError =
    error !== null && error.kind !== 'conflict' && error.fieldErrors.length === 0

  const passwordError = fieldErrors.password ?? error?.fieldError('password')

  return (
    <form noValidate onSubmit={(event) => void submit(event)} className="space-y-4">
      <TextField
        label="Email"
        type="email"
        autoComplete="username"
        value={email}
        error={fieldErrors.email ?? error?.fieldError('email') ?? emailTaken}
        onChange={(event) => {
          setEmail(event.target.value)
        }}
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

      {showFormError && (
        <p role="alert" className="bg-danger-soft px-3 py-2 text-sm text-danger">
          {error.message}
        </p>
      )}

      <Button type="submit" variant="primary" loading={submitting} className="w-full">
        {submitting ? 'Creating account…' : 'Create account'}
      </Button>
    </form>
  )
}
