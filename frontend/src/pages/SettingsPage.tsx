import { useState, type SyntheticEvent } from 'react'

import { useChangePassword, usePlugins, useServerSettings } from '../api/queries.ts'
import type { SettingItem } from '../api/types.ts'
import { ROLE_LABELS, useSession } from '../auth/session-context.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { inputClass, primaryButtonClass } from '../components/styles.ts'

const MIN_PASSWORD_LENGTH = 8

function PasswordField({
  id,
  label,
  value,
  onChange,
  autoComplete,
  error,
}: {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete: string
  error?: string | undefined
}) {
  return (
    <div className="flex flex-col gap-1 text-sm">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <input
        id={id}
        type="password"
        value={value}
        autoComplete={autoComplete}
        aria-invalid={error !== undefined}
        aria-describedby={error === undefined ? undefined : `${id}-error`}
        onChange={(event) => {
          onChange(event.target.value)
        }}
        className={inputClass}
      />
      {error !== undefined && (
        <p id={`${id}-error`} className="text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

function ChangePasswordForm() {
  const { replaceToken } = useSession()
  const mutation = useChangePassword()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [localError, setLocalError] = useState<{ field: 'next' | 'confirm'; message: string }>()
  const [changed, setChanged] = useState(false)

  function edit(setter: (value: string) => void) {
    return (value: string) => {
      setter(value)
      setLocalError(undefined)
      setChanged(false)
      if (mutation.error !== null) mutation.reset()
    }
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    if (next.length < MIN_PASSWORD_LENGTH) {
      setLocalError({
        field: 'next',
        message: `Use at least ${String(MIN_PASSWORD_LENGTH)} characters.`,
      })
      return
    }
    if (next !== confirm) {
      setLocalError({ field: 'confirm', message: 'The passwords do not match.' })
      return
    }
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
  const serverError =
    mutation.error !== null && serverNextError === undefined ? mutation.error.message : null

  return (
    <form
      noValidate
      aria-label="Change password"
      onSubmit={submit}
      className="space-y-4 rounded-lg border border-border bg-surface p-4"
    >
      <div>
        <h3 className="text-sm font-semibold">Change password</h3>
        <p className="mt-1 text-xs text-muted">
          Other signed-in sessions end when you change it. Your API keys keep working.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <PasswordField
          id="current-password"
          label="Current password"
          value={current}
          onChange={edit(setCurrent)}
          autoComplete="current-password"
        />
        <PasswordField
          id="new-password"
          label="New password"
          value={next}
          onChange={edit(setNext)}
          autoComplete="new-password"
          error={localError?.field === 'next' ? localError.message : serverNextError}
        />
        <PasswordField
          id="confirm-password"
          label="Confirm new password"
          value={confirm}
          onChange={edit(setConfirm)}
          autoComplete="new-password"
          error={localError?.field === 'confirm' ? localError.message : undefined}
        />
      </div>
      {serverError !== null && (
        <p role="alert" className="text-sm text-danger">
          {serverError}
        </p>
      )}
      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={mutation.isPending || current === '' || next === ''}
          className={primaryButtonClass}
        >
          {mutation.isPending ? 'Changing…' : 'Change password'}
        </button>
        <p role="status" aria-live="polite" className="text-sm text-muted empty:hidden">
          {changed ? 'Password changed.' : null}
        </p>
      </div>
    </form>
  )
}

function AccountSection() {
  const { user } = useSession()
  if (user === null) return null
  return (
    <section aria-labelledby="account-heading" className="space-y-4">
      <h2 id="account-heading" className="text-lg font-semibold">
        Account
      </h2>
      <dl className="grid gap-4 rounded-lg border border-border bg-surface p-4 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted">Email</dt>
          <dd className="font-medium break-all">{user.email}</dd>
        </div>
        <div>
          <dt className="text-muted">Role</dt>
          <dd className="font-medium">{ROLE_LABELS[user.role] ?? user.role}</dd>
        </div>
      </dl>
      <ChangePasswordForm />
    </section>
  )
}

function formatValue(item: SettingItem): string {
  const { value } = item
  if (item.secret) return value === true ? 'Set' : 'Not set'
  if (value === null || value === '') return 'Not set'
  if (typeof value === 'boolean') return value ? 'On' : 'Off'
  if (Array.isArray(value)) return value.length === 0 ? 'None' : value.join(', ')
  return String(value)
}

function ServerSection() {
  const settings = useServerSettings()

  return (
    <section aria-labelledby="server-heading" className="space-y-4">
      <div>
        <h2 id="server-heading" className="text-lg font-semibold">
          Server configuration
        </h2>
        <p className="mt-1 text-sm text-muted">
          Set through environment variables; change them and restart the API to apply. Secrets are
          shown only as set or not set.
        </p>
      </div>
      {settings.isPending ? (
        <LoadingState label="Loading server configuration…" />
      ) : settings.isError ? (
        <ErrorState
          title="Could not load the server configuration"
          message={settings.error.message}
          onRetry={() => {
            void settings.refetch()
          }}
        />
      ) : (
        settings.data.sections.map((section) => (
          <div
            key={section.title}
            className="overflow-x-auto rounded-lg border border-border bg-surface"
          >
            <table className="min-w-full divide-y divide-border text-sm">
              <caption className="bg-surface-muted px-4 py-2 text-left text-xs font-medium tracking-wide text-muted uppercase">
                {section.title}
              </caption>
              <tbody className="divide-y divide-border">
                {section.items.map((item) => (
                  <tr key={item.name}>
                    <th scope="row" className="w-1/2 px-4 py-2 text-left font-normal">
                      {item.label}
                      <span className="block font-mono text-xs text-muted">{item.name}</span>
                    </th>
                    <td
                      className={`px-4 py-2 break-all ${
                        item.secret && item.value !== true ? 'text-danger' : ''
                      }`}
                    >
                      {formatValue(item)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))
      )}
    </section>
  )
}

const PLUGIN_STATES: Record<string, string> = {
  loaded: 'Loaded',
  failed: 'Failed',
  available: 'Installed, not enabled',
}

function PluginsSection() {
  const plugins = usePlugins()
  return (
    <section aria-labelledby="plugins-heading" className="space-y-4">
      <div>
        <h2 id="plugins-heading" className="text-lg font-semibold">
          Plugins
        </h2>
        <p className="mt-1 text-sm text-muted">
          Scanners and notifiers from installed packages. A plugin loads only when its name is
          listed in <code className="font-mono">PLUGINS</code>.
        </p>
      </div>
      {plugins.isPending ? (
        <LoadingState label="Loading plugins…" />
      ) : plugins.isError ? (
        <ErrorState
          title="Could not load plugins"
          message={plugins.error.message}
          onRetry={() => {
            void plugins.refetch()
          }}
        />
      ) : plugins.data.items.length === 0 && plugins.data.missing.length === 0 ? (
        <p className="text-sm text-muted">No plugins are installed.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="min-w-full divide-y divide-border text-sm">
            <caption className="sr-only">Plugins</caption>
            <thead className="bg-surface-muted text-left text-xs font-medium tracking-wide text-muted uppercase">
              <tr>
                <th scope="col" className="px-4 py-2">
                  Name
                </th>
                <th scope="col" className="px-4 py-2">
                  Kind
                </th>
                <th scope="col" className="px-4 py-2">
                  Package
                </th>
                <th scope="col" className="px-4 py-2">
                  State
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {plugins.data.items.map((plugin) => (
                <tr key={`${plugin.kind}-${plugin.name}`}>
                  <th scope="row" className="px-4 py-2 text-left font-mono font-normal">
                    {plugin.name}
                  </th>
                  <td className="px-4 py-2">{plugin.kind}</td>
                  <td className="px-4 py-2">
                    {plugin.package === null
                      ? '—'
                      : `${plugin.package} ${plugin.version ?? ''}`.trim()}
                  </td>
                  <td className={`px-4 py-2 ${plugin.state === 'failed' ? 'text-danger' : ''}`}>
                    {PLUGIN_STATES[plugin.state] ?? plugin.state}
                    {plugin.error !== null && `: ${plugin.error}`}
                  </td>
                </tr>
              ))}
              {plugins.data.missing.map((name) => (
                <tr key={`missing-${name}`}>
                  <th scope="row" className="px-4 py-2 text-left font-mono font-normal">
                    {name}
                  </th>
                  <td className="px-4 py-2">—</td>
                  <td className="px-4 py-2">—</td>
                  <td className="px-4 py-2 text-danger">Listed in PLUGINS, not installed</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

/** Your account, and for admins the configuration the server is running with. */
export function SettingsPage() {
  const { user } = useSession()
  return (
    <>
      <PageHeader title="Settings" description="Your account and the server's configuration." />
      <div className="space-y-10">
        <AccountSection />
        {user?.role === 'admin' && <ServerSection />}
        {user?.role === 'admin' && <PluginsSection />}
      </div>
    </>
  )
}
