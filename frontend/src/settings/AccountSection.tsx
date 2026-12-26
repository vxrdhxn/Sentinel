import type { User } from '../api/types.ts'
import { ROLE_LABELS } from '../auth/session-context.ts'
import { PageSection } from '../components/PageSection.tsx'
import { ChangePasswordForm } from './ChangePasswordForm.tsx'

/** From the permission table in backend/app/auth/roles.py. */
const ROLE_REACH: Record<string, string> = {
  viewer: 'You can read findings, export them and create API keys.',
  analyst: 'You can read everything, start scans, work through findings and assign owners.',
  admin: 'You can do everything, including managing targets, rules, policies and webhooks.',
}

export function AccountSection({ user }: { user: User }) {
  return (
    <PageSection title="Account">
      <div className="account">
        <dl className="space-y-4">
          <div>
            <dt className="text-muted">Email</dt>
            <dd className="text-base font-medium [overflow-wrap:anywhere]">{user.email}</dd>
          </div>
          <div>
            <dt className="text-muted">Role</dt>
            <dd>
              <span className="text-base font-medium">{ROLE_LABELS[user.role] ?? user.role}</span>
              {ROLE_REACH[user.role] !== undefined && (
                <p className="max-w-prose text-muted">{ROLE_REACH[user.role]}</p>
              )}
            </dd>
          </div>
        </dl>
        <ChangePasswordForm />
      </div>
    </PageSection>
  )
}
