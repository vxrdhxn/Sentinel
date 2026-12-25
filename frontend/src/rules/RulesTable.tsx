import { useRef, useState } from 'react'

import { useDeleteRule, useUpdateRule } from '../api/queries.ts'
import type { DetectionRule } from '../api/types.ts'
import { ConfirmDelete } from '../components/ConfirmDelete.tsx'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { ruleLimits } from './format.ts'

const COLUMNS = ['Rule', 'Pattern', 'State']

interface RuleRowsProps {
  rule: DetectionRule
  added: boolean
  canManage: boolean
  columnCount: number
  confirming: boolean
  onConfirm: (confirming: boolean) => void
  /** Says what was done, once it is done. */
  onChanged: (message: string) => void
}

/** One rule, and beneath it the question asked before deleting it. */
function RuleRows({
  rule,
  added,
  canManage,
  columnCount,
  confirming,
  onConfirm,
  onChanged,
}: RuleRowsProps) {
  const toggle = useUpdateRule(rule.id)
  const remove = useDeleteRule()
  const deleteButton = useRef<HTMLButtonElement>(null)

  function deleteRule() {
    // The promise settles even when the refreshed list has already removed this row.
    void remove.mutateAsync(rule.id).then(
      () => {
        onChanged(`Deleted ${rule.id}. It is not used in scans started from now on.`)
      },
      () => undefined,
    )
  }

  return (
    <>
      <tr
        role="row"
        data-row={rule.id}
        data-enabled={rule.enabled}
        data-added={added}
        data-open={confirming}
        className="ruled-row managed-row rule-row"
      >
        <th role="rowheader" scope="row" aria-label={rule.id} className="managed-name">
          {rule.id}
          <p className="text-sm font-normal">{rule.description}</p>
        </th>
        <td role="cell" className="rule-pattern">
          <code className="rule-regex">{rule.regex}</code>
          <p className="rule-limits">{ruleLimits(rule)}</p>
        </td>
        <td role="cell" className="rule-state">
          {rule.enabled ? 'Enabled' : 'Disabled'}
        </td>
        {canManage && (
          <td role="cell" className="managed-actions">
            <div>
              <button
                type="button"
                className="row-action"
                disabled={toggle.isPending}
                aria-label={`${rule.enabled ? 'Disable' : 'Enable'} ${rule.id}`}
                onClick={() => {
                  toggle.mutate(
                    { enabled: !rule.enabled },
                    {
                      onSuccess: (saved) => {
                        onChanged(`${saved.enabled ? 'Enabled' : 'Disabled'} ${saved.id}.`)
                      },
                    },
                  )
                }}
              >
                {rule.enabled ? 'Disable' : 'Enable'}
              </button>
              <button
                ref={deleteButton}
                type="button"
                className="row-action"
                data-danger="true"
                aria-expanded={confirming}
                aria-label={`Delete ${rule.id}`}
                onClick={() => {
                  onConfirm(!confirming)
                }}
              >
                Delete
              </button>
            </div>
            {toggle.error !== null && (
              <p role="alert" className="mt-1 text-xs whitespace-normal text-danger">
                {toggle.error.message}
              </p>
            )}
          </td>
        )}
      </tr>
      {confirming && (
        <tr role="row" data-row={`${rule.id} delete`} className="managed-panel">
          <td role="cell" colSpan={columnCount} data-danger="true">
            <ConfirmDelete
              label={`Delete ${rule.id}`}
              noun="rule"
              pending={remove.isPending}
              error={remove.error}
              onDelete={deleteRule}
              onKeep={() => {
                onConfirm(false)
                deleteButton.current?.focus()
              }}
            >
              Delete <span className="font-medium">{rule.id}</span>? Findings it already produced
              are kept.
              {rule.enabled && ' To stop using it for now, disable it instead.'}
            </ConfirmDelete>
          </td>
        </tr>
      )}
    </>
  )
}

interface RulesTableProps {
  rules: DetectionRule[]
  addedId: string | null
  canManage: boolean
  onChanged: (message: string) => void
}

export function RulesTable({ rules, addedId, canManage, onChanged }: RulesTableProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  const order = rules.map((rule) => rule.id).join('\n')
  useRowMotion(bodyRef, `${order}\n${confirming ?? ''}`)

  return (
    <div className="ruled-frame">
      <table role="table" className="ruled-table">
        <caption className="sr-only">Detection rules</caption>
        <thead role="rowgroup">
          <tr role="row">
            {COLUMNS.map((column) => (
              <th key={column} role="columnheader" scope="col">
                {column}
              </th>
            ))}
            {canManage && (
              <th role="columnheader" scope="col">
                <span className="sr-only">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody ref={bodyRef} role="rowgroup">
          {rules.map((rule) => (
            <RuleRows
              key={rule.id}
              rule={rule}
              added={rule.id === addedId}
              canManage={canManage}
              columnCount={COLUMNS.length + 1}
              confirming={confirming === rule.id}
              onConfirm={(next) => {
                setConfirming(next ? rule.id : null)
              }}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
