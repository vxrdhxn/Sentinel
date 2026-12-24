import { useId, type ComponentProps, type ReactNode } from 'react'

import { inputClass, selectClass } from './styles.ts'

interface FieldProps {
  label: string
  hint?: ReactNode
  error?: string | undefined
}

interface FieldShellProps extends FieldProps {
  id: string
  children: ReactNode
}

const hintId = (id: string) => `${id}-hint`
const errorId = (id: string) => `${id}-error`

/** What a screen reader reads after the label: the error first, then the hint. */
function describedBy(id: string, { hint, error }: Omit<FieldProps, 'label'>): string | undefined {
  const ids = [
    error === undefined ? null : errorId(id),
    hint === undefined ? null : hintId(id),
  ].filter((item) => item !== null)
  return ids.length === 0 ? undefined : ids.join(' ')
}

function FieldShell({ id, label, hint, error, children }: FieldShellProps) {
  return (
    <div className="flex flex-col gap-1 text-sm">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      {children}
      {error !== undefined && (
        <p id={errorId(id)} className="text-danger">
          {error}
        </p>
      )}
      {hint !== undefined && (
        <p id={hintId(id)} className="text-xs text-muted">
          {hint}
        </p>
      )}
    </div>
  )
}

export function TextField({
  label,
  hint,
  error,
  ...props
}: FieldProps & Omit<ComponentProps<'input'>, 'id' | 'className'>) {
  const id = useId()
  return (
    <FieldShell id={id} label={label} hint={hint} error={error}>
      <input
        id={id}
        aria-invalid={error !== undefined}
        aria-describedby={describedBy(id, { hint, error })}
        className={inputClass}
        {...props}
      />
    </FieldShell>
  )
}

export function SelectField({
  label,
  hint,
  error,
  children,
  ...props
}: FieldProps & Omit<ComponentProps<'select'>, 'id' | 'className'>) {
  const id = useId()
  return (
    <FieldShell id={id} label={label} hint={hint} error={error}>
      <select
        id={id}
        aria-invalid={error !== undefined}
        aria-describedby={describedBy(id, { hint, error })}
        className={selectClass}
        {...props}
      >
        {children}
      </select>
    </FieldShell>
  )
}
