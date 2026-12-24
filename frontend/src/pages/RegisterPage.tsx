import { useState, type SyntheticEvent } from 'react'
import { Navigate } from 'react-router'

import { isApiError, type ApiError } from '../api/errors.ts'
import { registerAccount, useAuthOptions } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { inputClass, primaryButtonClass } from '../components/styles.ts'
import { LoadingState } from '../components/LoadingState.tsx'
import { Link } from '../navigation/links.tsx'

/** Same rules as RegisterRequest in backend/app/api/v1/schemas/auth.py. */
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 128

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

const signInLink = (
  <p className="mt-6 text-center text-sm text-muted">
    Already have an account?{' '}
    <Link to="/login" className="text-accent hover:underline">
      Sign in
    </Link>
  </p>
)

interface TextFieldProps {
  id: string
  label: string
  type: 'email' | 'password'
  autoComplete: string
  value: string
  error: string | undefined
  hint?: string
  onChange: (value: string) => void
}

function TextField({
  id,
  label,
  type,
  autoComplete,
  value,
  error,
  hint,
  onChange,
}: TextFieldProps) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ')
  return (
    <div className="flex flex-col gap-1 text-sm">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type={type}
        autoComplete={autoComplete}
        value={value}
        onChange={(event) => {
          onChange(event.target.value)
        }}
        aria-invalid={error !== undefined}
        aria-describedby={describedBy === '' ? undefined : describedBy}
        className={inputClass}
      />
      {hint !== undefined && (
        <p id={`${id}-hint`} className="text-xs text-muted">
          {hint}
        </p>
      )}
      {error !== undefined && (
        <p id={`${id}-error`} className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

/** Self-registration (#127). New accounts are read-only viewers until an admin promotes them. */
export function RegisterPage() {
  const session = useSession()
  const options = useAuthOptions()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (session.status === 'authenticated') {
    return <Navigate to="/" replace />
  }

  if (options.isPending) return <LoadingState label="Loading…" />

  if (options.data?.self_registration !== true) {
    return (
      <>
        <h1 className="text-xl font-semibold tracking-tight">Create an account</h1>
        <p className="mt-3 text-sm text-muted">
          Accounts are created by an administrator. Ask yours for access.
        </p>
        {signInLink}
      </>
    )
  }

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors = validate(email, password, confirm)
    setFieldErrors(errors)
    setError(null)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      await registerAccount({ email: email.trim(), password })
      await session.signIn(email.trim(), password)
      // The session update re-renders this page into a redirect.
    } catch (caught) {
      setError(isApiError(caught) ? caught : null)
      setSubmitting(false)
    }
  }

  const emailError =
    fieldErrors.email ??
    error?.fieldError('email') ??
    (error?.kind === 'conflict' ? 'An account with this email already exists.' : undefined)
  const passwordError = fieldErrors.password ?? error?.fieldError('password')
  const formError =
    error !== null && error.kind !== 'conflict' && error.fieldErrors.length === 0
      ? error.message
      : null

  return (
    <>
      <h1 className="text-xl font-semibold tracking-tight">Create an account</h1>
      <p className="mt-2 text-sm text-muted">
        New accounts can view targets, scans and findings. An administrator can give you more
        access.
      </p>

      <form noValidate onSubmit={(event) => void submit(event)} className="mt-6 space-y-4">
        <TextField
          id="register-email"
          label="Email"
          type="email"
          autoComplete="username"
          value={email}
          error={emailError}
          onChange={setEmail}
        />
        <TextField
          id="register-password"
          label="Password"
          type="password"
          autoComplete="new-password"
          value={password}
          error={passwordError}
          hint={`At least ${String(PASSWORD_MIN_LENGTH)} characters.`}
          onChange={setPassword}
        />
        <TextField
          id="register-confirm"
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          error={fieldErrors.confirm}
          onChange={setConfirm}
        />

        {formError !== null && (
          <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
            {formError}
          </p>
        )}

        <button type="submit" disabled={submitting} className={`${primaryButtonClass} w-full`}>
          {submitting ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      {signInLink}
    </>
  )
}
