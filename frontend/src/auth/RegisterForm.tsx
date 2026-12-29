import { useState, type SyntheticEvent } from 'react'

import { isApiError, type ApiError } from '../api/errors.ts'
import { registerAccount } from '../api/queries.ts'
import type { AccountType } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'
import { TEAM_NAME_MAX_LENGTH } from './account.ts'
import { passwordProblem, PASSWORD_MIN_LENGTH } from './passwordRules.ts'
import { useSession } from './session-context.ts'

interface FieldErrors {
  teamName?: string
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
  const problem = passwordProblem(password)
  if (problem !== undefined) errors.password = problem
  if (confirm !== password) errors.confirm = 'The passwords do not match.'
  return errors
}

/** Creates an account and signs it in. The page that shows this form decides where to go next. */
export function RegisterForm({ accountType }: { accountType: AccountType }) {
  const { signIn } = useSession()
  const team = accountType === 'team'
  const [teamName, setTeamName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors = validate(email, password, confirm)
    if (team && teamName.trim() === '') errors.teamName = 'Enter a name for your team.'
    setFieldErrors(errors)
    setError(null)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      await registerAccount({
        email: email.trim(),
        password,
        account_type: accountType,
        team_name: team ? teamName.trim() : null,
      })
      await signIn(email.trim(), password, accountType)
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
      {team && (
        <TextField
          label="Team name"
          autoComplete="organization"
          maxLength={TEAM_NAME_MAX_LENGTH}
          value={teamName}
          hint="Your teammates see it when you invite them."
          error={fieldErrors.teamName ?? error?.fieldError('team_name')}
          onChange={(event) => {
            setTeamName(event.target.value)
          }}
        />
      )}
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
        {submitting ? 'Signing up…' : 'Sign up'}
      </Button>
    </form>
  )
}
