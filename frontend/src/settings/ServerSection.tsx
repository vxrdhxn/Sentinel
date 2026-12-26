import { useId, useState } from 'react'

import { useServerSettings } from '../api/queries.ts'
import type { ServerSettings, SettingItem } from '../api/types.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { TextField } from '../components/Field.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { countSettings, describeValue, searchSettings } from './format.ts'

function SettingRow({ item }: { item: SettingItem }) {
  const value = describeValue(item)
  return (
    <tr role="row" className="setting" data-tone={value.tone}>
      <th role="rowheader" scope="row" aria-label={item.label}>
        {item.label}
        <span className="setting-variable">{item.name}</span>
      </th>
      <td role="cell">
        <span className="setting-value">{value.text}</span>
        {value.note !== undefined && <span className="setting-note">{value.note}</span>}
      </td>
    </tr>
  )
}

function SettingGroup({ section }: { section: ServerSettings['sections'][number] }) {
  const headingId = useId()
  return (
    <div className="setting-group">
      <h3 id={headingId} className="font-semibold">
        {section.title}
      </h3>
      <table role="table" aria-labelledby={headingId}>
        <tbody role="rowgroup">
          {section.items.map((item) => (
            <SettingRow key={item.name} item={item} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Every setting, narrowed by a search over what it does and the variable that sets it. */
function SettingSheet({ settings }: { settings: ServerSettings }) {
  const [search, setSearch] = useState('')
  const found = searchSettings(settings.sections, search)
  const total = countSettings(settings.sections)
  const count = countSettings(found)

  return (
    <>
      <div className="mb-5 flex flex-wrap items-end gap-x-4 gap-y-2">
        <div className="w-full max-w-sm">
          <TextField
            type="search"
            label="Find a setting"
            placeholder="token, timeout, AWS_…"
            autoComplete="off"
            spellCheck={false}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
            }}
          />
        </div>
        <p role="status" aria-live="polite" className="py-1.5 text-muted">
          {search.trim() === ''
            ? `${String(total)} settings`
            : count === 0
              ? `No setting matches “${search.trim()}”.`
              : `${String(count)} of ${String(total)} settings`}
        </p>
      </div>
      <div className="setting-sheet">
        {found.map((section) => (
          <SettingGroup key={section.title} section={section} />
        ))}
      </div>
    </>
  )
}

/** The configuration the server is running with. */
export function ServerSection() {
  const settings = useServerSettings()

  return (
    <PageSection title="Server configuration">
      <p className="mb-5 max-w-prose text-muted">
        {settings.data !== undefined && (
          <>
            This server runs as <span className="text-fg">{settings.data.environment}</span>.{' '}
          </>
        )}
        To change a setting, edit its environment variable and restart the API. Secrets are shown
        only as set or not set.
      </p>
      {settings.isPending ? (
        <SheetLoading label="Loading server configuration…" />
      ) : settings.isError ? (
        <ErrorState
          title="Could not load the server configuration"
          message={settings.error.message}
          onRetry={() => {
            void settings.refetch()
          }}
        />
      ) : (
        <SettingSheet settings={settings.data} />
      )}
    </PageSection>
  )
}
