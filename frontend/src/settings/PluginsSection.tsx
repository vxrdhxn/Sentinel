import type { ReactNode } from 'react'

import { usePlugins } from '../api/queries.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'

const STATES: Record<string, string> = {
  loaded: 'Loaded',
  failed: 'Failed',
  available: 'Installed, not enabled',
}

interface PluginRowProps {
  name: string
  /** What it adds, and the package it comes from. */
  origin: string
  state: string
  problem?: ReactNode
}

function PluginRow({ name, origin, state, problem }: PluginRowProps) {
  const broken = problem !== undefined
  return (
    <tr role="row" data-broken={broken} className="ruled-row managed-row plugin-row">
      <th role="rowheader" scope="row" aria-label={name} className="managed-name">
        <span className="font-mono">{name}</span>
        <p className="text-sm font-normal text-muted">{origin}</p>
      </th>
      <td role="cell" className="plugin-state">
        <p className="font-medium">{state}</p>
        {broken && <p className="text-muted">{problem}</p>}
      </td>
    </tr>
  )
}

function origin(kind: string, name: string | null, version: string | null): string {
  const label = kind.charAt(0).toUpperCase() + kind.slice(1)
  return name === null ? label : `${label} from ${name} ${version ?? ''}`.trim()
}

export function PluginsSection() {
  const plugins = usePlugins()

  return (
    <PageSection title="Plugins">
      <p className="mb-3 max-w-prose text-muted">
        Scanners and notifiers from installed packages. A plugin loads only when its name is listed
        in <code className="font-mono text-fg">PLUGINS</code>.
      </p>
      {plugins.isPending ? (
        <SheetLoading label="Loading plugins…" />
      ) : plugins.isError ? (
        <ErrorState
          title="Could not load plugins"
          message={plugins.error.message}
          onRetry={() => {
            void plugins.refetch()
          }}
        />
      ) : plugins.data.items.length === 0 && plugins.data.missing.length === 0 ? (
        <p>No plugins are installed.</p>
      ) : (
        <div className="ruled-frame">
          <table role="table" className="ruled-table">
            <caption className="sr-only">Plugins</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col">
                  Plugin
                </th>
                <th role="columnheader" scope="col">
                  State
                </th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {plugins.data.missing.map((name) => (
                <PluginRow
                  key={`missing-${name}`}
                  name={name}
                  origin="Unknown package"
                  state="Not installed"
                  problem={
                    <>
                      Listed in <code className="font-mono">PLUGINS</code>, but no installed package
                      provides it.
                    </>
                  }
                />
              ))}
              {plugins.data.items.map((plugin) => (
                <PluginRow
                  key={`${plugin.kind}-${plugin.name}`}
                  name={plugin.name}
                  origin={origin(plugin.kind, plugin.package, plugin.version)}
                  state={STATES[plugin.state] ?? plugin.state}
                  problem={
                    plugin.state === 'failed'
                      ? (plugin.error ?? 'No reason was given.')
                      : (plugin.error ?? undefined)
                  }
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageSection>
  )
}
