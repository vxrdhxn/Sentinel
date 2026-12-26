import { Fragment, useRef, useState } from 'react'
import { useViewTransitionState } from 'react-router'

import type { RepositoryTarget, ScanStatus } from '../api/types.ts'
import { ScanStatusBadge } from '../components/Badge.tsx'
import { findingsLink } from '../dashboard/summary.ts'
import { formatDateTime } from '../findings/events.ts'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { Link } from '../navigation/links.tsx'
import { ConnectionCheck } from './ConnectionCheck.tsx'
import { DeleteTarget } from './DeleteTarget.tsx'
import { locationOf } from './location.ts'
import { TargetForm } from './TargetForm.tsx'
import { PROVIDER_LABELS } from './validation.ts'

const COLUMNS = ['Target', 'Location', 'Last scan', 'Findings', 'Actions']

/** What can unfold beneath a target's row. */
type Panel = 'check' | 'edit' | 'delete'

interface PanelButtonProps {
  panel: Panel
  open: boolean
  label: string
  text: string
  onToggle: (panel: Panel, button: HTMLButtonElement) => void
}

function PanelButton({ panel, open, label, text, onToggle }: PanelButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-expanded={open}
      className="row-action"
      data-danger={panel === 'delete'}
      onClick={(event) => {
        onToggle(panel, event.currentTarget)
      }}
    >
      {text}
    </button>
  )
}

function LastScan({ scan, fallback }: { scan: ScanStatus | undefined; fallback: string }) {
  if (scan === undefined) return <span className="text-muted">{fallback}</span>
  return (
    <Link to={`/scans/${scan.scan_id}`} className="target-scan-link">
      <span className="sr-only">Last scan of {scan.target_id}:</span>{' '}
      <ScanStatusBadge status={scan.status} />{' '}
      <span className="ruled-link">{formatDateTime(scan.started_at ?? scan.created_at)}</span>
    </Link>
  )
}

interface TargetRowProps {
  target: RepositoryTarget
  lastScan: ScanStatus | undefined
  noScanText: string
  /** Undefined while the counts load, or when they could not be loaded. */
  findingCount: number | undefined
  /** Just added: marked in the margin. */
  added: boolean
  canScan: boolean
  canManage: boolean
  open: Panel | null
  onToggle: PanelButtonProps['onToggle']
}

function TargetRow({
  target,
  lastScan,
  noScanText,
  findingCount,
  added,
  canScan,
  canManage,
  open,
  onToggle,
}: TargetRowProps) {
  const { place, details } = locationOf(target)
  // The name is carried into the title of the scan it opens, and back.
  const carried = useViewTransitionState(`/scans/${lastScan?.scan_id ?? ''}`)
  const canCheck = canManage && (target.provider === 'kubernetes' || target.provider === 'aws')

  return (
    <tr
      role="row"
      data-row={target.id}
      data-added={added}
      data-open={open !== null}
      className="ruled-row managed-row target-row"
    >
      <th role="rowheader" scope="row" className="managed-name">
        <span style={carried ? { viewTransitionName: 'opened-title' } : undefined}>
          {target.id}
        </span>
      </th>
      <td role="cell" className="target-location">
        <span className="target-place">{place}</span>
        <span className="target-details">
          <span>{PROVIDER_LABELS[target.provider]}</span>
          {details.map((detail) => (
            <span key={detail}>{detail}</span>
          ))}
        </span>
      </td>
      <td role="cell" className="target-scan">
        <LastScan scan={lastScan} fallback={noScanText} />
      </td>
      <td role="cell" className="ruled-figure target-count" data-quiet={findingCount === 0}>
        <Link to={findingsLink({ target: target.id })} className="ruled-link">
          {findingCount ?? <span className="target-count-unknown">View</span>}{' '}
          <span className="target-count-word">{findingCount === 1 ? 'finding' : 'findings'}</span>{' '}
          <span className="sr-only">for {target.id}</span>
        </Link>
      </td>
      <td role="cell" className="managed-actions">
        <div>
          {canScan && (
            <Link
              to={`/scans?target=${encodeURIComponent(target.id)}`}
              aria-label={`Start scan of ${target.id}`}
              className="row-action"
            >
              Start scan
            </Link>
          )}
          {canCheck && (
            <PanelButton
              panel="check"
              open={open === 'check'}
              label={`Check connection to ${target.id}`}
              text="Check connection"
              onToggle={onToggle}
            />
          )}
          {canManage && (
            <>
              <PanelButton
                panel="edit"
                open={open === 'edit'}
                label={`Edit ${target.id}`}
                text="Edit"
                onToggle={onToggle}
              />
              <PanelButton
                panel="delete"
                open={open === 'delete'}
                label={`Delete ${target.id}`}
                text="Delete"
                onToggle={onToggle}
              />
            </>
          )}
        </div>
      </td>
    </tr>
  )
}

interface TargetsTableProps {
  targets: RepositoryTarget[]
  lastScans: Map<string, ScanStatus>
  /** Shown for a target without a last scan: never scanned, still loading, or unknown. */
  noScanText: string
  /** Undefined while the counts load, or when they could not be loaded. */
  findingCounts: Map<string, number> | undefined
  addedId: string | null
  canScan: boolean
  canManage: boolean
  onSaved: (targetId: string) => void
  onDeleted: (targetId: string) => void
}

/** Every target, with its forms and checks unfolding beneath its own row. */
export function TargetsTable({
  targets,
  lastScans,
  noScanText,
  findingCounts,
  addedId,
  canScan,
  canManage,
  onSaved,
  onDeleted,
}: TargetsTableProps) {
  const [open, setOpen] = useState<{ targetId: string; panel: Panel } | null>(null)
  const openedBy = useRef<HTMLButtonElement | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  const order = targets.map((target) => target.id).join('\n')
  useRowMotion(bodyRef, `${order}\n${open?.targetId ?? ''} ${open?.panel ?? ''}`)

  function close() {
    setOpen(null)
    openedBy.current?.focus()
  }

  function renderPanel(target: RepositoryTarget, panel: Panel) {
    if (panel === 'check') return <ConnectionCheck target={target} />
    if (panel === 'edit') {
      return (
        <TargetForm
          target={target}
          onCancel={close}
          onSaved={() => {
            close()
            onSaved(target.id)
          }}
        />
      )
    }
    return (
      <DeleteTarget
        targetId={target.id}
        onKeep={close}
        onDeleted={() => {
          setOpen(null)
          onDeleted(target.id)
        }}
      />
    )
  }

  return (
    <div className="ruled-frame">
      <div aria-hidden="true" className="h-0.5" />
      <table role="table" className="ruled-table">
        <caption className="sr-only">Targets</caption>
        <thead role="rowgroup">
          <tr role="row">
            {COLUMNS.map((column) => (
              <th key={column} role="columnheader" scope="col" data-numeric={column === 'Findings'}>
                <span className={column === 'Actions' ? 'sr-only' : undefined}>{column}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody ref={bodyRef} role="rowgroup">
          {targets.map((target) => {
            const panel = open?.targetId === target.id ? open.panel : null
            return (
              <Fragment key={target.id}>
                <TargetRow
                  target={target}
                  lastScan={lastScans.get(target.id)}
                  noScanText={noScanText}
                  findingCount={
                    findingCounts === undefined ? undefined : (findingCounts.get(target.id) ?? 0)
                  }
                  added={target.id === addedId}
                  canScan={canScan}
                  canManage={canManage}
                  open={panel}
                  onToggle={(next, button) => {
                    openedBy.current = button
                    setOpen(panel === next ? null : { targetId: target.id, panel: next })
                  }}
                />
                {panel !== null && (
                  <tr role="row" data-row={`${target.id} ${panel}`} className="managed-panel">
                    <td role="cell" colSpan={COLUMNS.length} data-danger={panel === 'delete'}>
                      {renderPanel(target, panel)}
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
