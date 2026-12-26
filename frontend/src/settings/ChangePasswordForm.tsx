import { useState, type SyntheticEvent } from 'react'

import { useChangePassword } from '../api/queries.ts'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from '../auth/passwordRules.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { TextField } from '../components/Field.tsx'

interface FieldErrors {
  next?: string
  confirm?: string
}

function validate(next: string, confirm: string): FieldErrors {
  if (next.length < PASSWORD_MIN_LENGTH) {
    return { next: `Use at least ${String(PASSWORD_MIN_LENGTH)} characters.` }
  }
  if (next.length > PASSWORD_MAX_LENGTH) {
    return { next: `Use at most ${String(PASSWORD_MAX_LENGTH)} characters.` }
  }
  return next === confirm ? {} : { confirm: 'The passwords do not match.' }
}

export function ChangePasswordForm() {
  const { replaceToken } = useSession()
  const mutation = useChangePassword()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [changed, setChanged] = useState(false)

  function edit(setter: (value: string) => void, value: string) {
    setter(value)
    setFieldErrors({})
    setChanged(false)
    if (mutation.error !== null) mutation.reset()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const errors = validate(next, confirm)
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return
    mutation.mutate(
      { current_password: current, new_password: next },
      {
        onSuccess: (token) => {
          replaceToken(token.access_token, token.expires_in)
          setCurrent('')
          setNext('')
          setConfirm('')
          setChanged(true)
        },
      },
    )
  }

  const serverNextError = mutation.error?.fieldError('new_password')
  const otherError =
    mutation.error !== null && serverNextError === undefined ? mutation.error.message : null
  const nextError = fieldErrors.next ?? serverNextError

  return (
    <form noValidate aria-label="Change password" onSubmit={submit} className="max-w-sm space-y-4">
      <div>
        <h3 className="font-semibold">Change password</h3>
        <p className="mt-1 text-muted">
          Your other sessions are signed out. Your API keys keep working.
        </p>
      </div>
      <TextField
        label="Current password"
        type="password"
        autoComplete="current-password"
        value={current}
        onChange={(event) => {
          edit(setCurrent, event.target.value)
        }}
      />
      <TextField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint={
          nextError === undefined
            ? `At least ${String(PASSWORD_MIN_LENGTH)} characters.`
            : undefined
        }
        error={nextError}
        value={next}
        onChange={(event) => {
          edit(setNext, event.target.value)
        }}
      />
      <TextField
        label="Confirm new password"
        type="password"
        autoComplete="new-password"
        error={fieldErrors.confirm}
        value={confirm}
        onChange={(event) => {
          edit(setConfirm, event.target.value)
        }}
      />
      {otherError !== null && (
        <p role="alert" className="text-danger">
          {otherError}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="submit"
          variant="primary"
          loading={mutation.isPending}
          disabled={current === '' || next === ''}
        >
          {mutation.isPending ? 'Changing…' : 'Change password'}
        </Button>
        <p role="status" aria-live="polite" className="text-muted">
          {changed && 'Password changed.'}
        </p>
      </div>
    </form>
  )
}
