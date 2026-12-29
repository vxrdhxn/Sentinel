import { useState, type SyntheticEvent } from 'react'

import { isApiError, type ApiError } from '../api/errors.ts'
import type { AccountType } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { useSession } from './session-context.ts'

interface FieldErrors {
  email?: string
  password?: string
}

function validate(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {}
  const trimmed = email.trim()
  if (trimmed === '') errors.email = 'Enter your email address.'
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed))
    errors.email = 'Enter a valid email address.'
  if (password === '') errors.password = 'Enter your password.'
  return errors
}

/** Signs in through the session. The page that shows this form decides where to go next. */
export function SignInForm({ accountType }: { accountType: AccountType }) {
  const { signIn } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [failure, setFailure] = useState<{ error: ApiError; type: AccountType } | null>(null)
  const [submitting, setSubmitting] = useState(false)
  // What went wrong with one kind of account says nothing about the other.
  const error = failure?.type === accountType ? failure.error : null

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors = validate(email, password)
    setFieldErrors(errors)
    setFailure(null)
    if (errors.email !== undefined || errors.password !== undefined) return

    setSubmitting(true)
    try {
      await signIn(email.trim(), password, accountType)
    } catch (caught) {
      const reason = isApiError(caught) ? caught : null
      setFailure(reason === null ? null : { error: reason, type: accountType })
      // A conflict means the password was right: only the type has to change.
      if (reason?.kind !== 'conflict') setPassword('')
      setSubmitting(false)
    }
  }

  return (
    <form noValidate onSubmit={(event) => void submit(event)} className="space-y-4">
      <TextField
        label="Email"
        type="email"
        autoComplete="username"
        value={email}
        error={fieldErrors.email ?? error?.fieldError('email')}
        onChange={(event) => {
          setEmail(event.target.value)
        }}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="current-password"
        value={password}
        error={fieldErrors.password ?? error?.fieldError('password')}
        onChange={(event) => {
          setPassword(event.target.value)
        }}
      />

      {error?.fieldErrors.length === 0 && (
        <p role="alert" className="bg-danger-soft px-3 py-2 text-sm text-danger">
          {error.message}
        </p>
      )}

      <Button type="submit" variant="primary" loading={submitting} className="w-full">
        {submitting ? 'Logging in…' : 'Log in'}
      </Button>
    </form>
  )
}
