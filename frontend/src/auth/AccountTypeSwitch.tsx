import type { AccountType } from '../api/types.ts'

const TYPES = [
  { value: 'personal', label: 'Personal', about: 'Just you' },
  { value: 'team', label: 'Team', about: 'You and teammates' },
] as const

interface AccountTypeSwitchProps {
  value: AccountType
  onChange: (value: AccountType) => void
}

/** The first question when logging in or signing up: which of the two kinds of account. */
export function AccountTypeSwitch({ value, onChange }: AccountTypeSwitchProps) {
  return (
    <fieldset className="account-switch" data-value={value}>
      <legend className="sr-only">Account type</legend>
      {TYPES.map((type) => (
        <label key={type.value}>
          <input
            type="radio"
            name="account-type"
            value={type.value}
            checked={type.value === value}
            onChange={() => {
              onChange(type.value)
            }}
            className="sr-only"
          />
          <span className="font-medium">{type.label}</span>{' '}
          <span className="account-switch-about">{type.about}</span>
        </label>
      ))}
    </fieldset>
  )
}
