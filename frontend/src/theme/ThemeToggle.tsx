import { useTheme, type ThemePreference } from './theme-context.ts'

const OPTIONS: { value: ThemePreference; label: string }[] = [
  { value: 'system', label: 'System' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

export function ThemeToggle() {
  const { preference, setPreference } = useTheme()

  return (
    <label className="flex items-center gap-2 text-sm text-muted">
      Theme
      <select
        value={preference}
        onChange={(event) => {
          setPreference(event.target.value as ThemePreference)
        }}
        className="rounded-md border border-border bg-surface px-2 py-1 text-fg focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none"
      >
        {OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}
