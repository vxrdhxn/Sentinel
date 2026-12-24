import { useState, type CSSProperties } from 'react'

import { ROLE_LABELS } from '../auth/session-context.ts'
import { Choice } from './Choice.tsx'

type Role = 'viewer' | 'analyst' | 'admin'

/** From the permission table in backend/app/auth/roles.py. Each role adds to the one before. */
const ACTIONS: { role: Role; label: string }[] = [
  { role: 'viewer', label: 'See every target and scan' },
  { role: 'viewer', label: 'Read findings and how to fix them' },
  { role: 'viewer', label: 'Export findings to CSV' },
  { role: 'viewer', label: 'Create your own API keys' },
  { role: 'analyst', label: 'Start and cancel scans' },
  { role: 'analyst', label: 'Confirm and close findings' },
  { role: 'analyst', label: 'Assign owners and add notes' },
  { role: 'admin', label: 'Add and remove targets' },
  { role: 'admin', label: 'Write rules and policies' },
  { role: 'admin', label: 'Connect webhooks' },
  { role: 'admin', label: 'Change what others may do' },
]

const ROLES = (['viewer', 'analyst', 'admin'] as const).map((value) => ({
  value,
  label: ROLE_LABELS[value] ?? value,
}))

const SUMMARIES: Record<Role, string> = {
  viewer: 'New accounts start here. An administrator can move your line.',
  analyst: 'Analysts run the scans and work through the findings.',
  admin: 'Administrators decide what is scanned, and who does what.',
}

/** The number of actions, from the top, that a role may take. */
function reach(role: Role): number {
  return ACTIONS.findLastIndex((action) => action.role === role) + 1
}

/** Everything people can do in Sentinel, with a line drawn where a role's access ends. */
export function AccessScene() {
  const [role, setRole] = useState<Role>('viewer')
  const allowed = reach(role)

  return (
    <section aria-label="What each role can do" className="px-gutter pt-8 pb-12 lg:pt-0">
      <Choice legend="Show what this role can do" options={ROLES} value={role} onChange={setRole} />
      <p aria-live="polite" className="mt-4 max-w-prose text-muted">
        {SUMMARIES[role]}
      </p>

      <div className="access-frame mt-6">
        <ol className="access-list" style={{ '--allowed': allowed } as CSSProperties}>
          {ACTIONS.map((action, index) => {
            const open = index < allowed
            return (
              <li key={action.label} className="access-row" data-open={open}>
                <span>{action.label}</span>
                {!open && (
                  <span className="font-sans text-xs font-normal tracking-normal">
                    <span className="sr-only">needs </span>
                    {ROLE_LABELS[action.role]}
                  </span>
                )}
              </li>
            )
          })}
        </ol>
      </div>
    </section>
  )
}
