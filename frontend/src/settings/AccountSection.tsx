import type { User } from '../api/types.ts'
import { managesPeople, standing } from '../auth/account.ts'
import { PageSection } from '../components/PageSection.tsx'
import { ChangePasswordForm } from './ChangePasswordForm.tsx'

/** From the permission table in backend/app/auth/roles.py. */
const ROLE_REACH: Record<string, string> = {
  viewer: 'You can read findings, export them and create API keys.',
  analyst: 'You can read everything, start scans, work through findings and assign owners.',
  admin: 'You can do everything except manage people: only the owner does that.',
}

function reach(user: User): string | undefined {
  if (user.workspace.kind === 'personal') {
    return 'Only you can see your targets, scans and findings, and you can do everything with them.'
  }
  if (managesPeople(user)) {
    return 'You can do everything, including inviting people and choosing their roles.'
  }
  return ROLE_REACH[user.role]
}

export function AccountSection({ user }: { user: User }) {
  const about = reach(user)
  return (
    <PageSection title="Account">
      <div className="account">
        <dl className="space-y-4">
          <div>
            <dt className="text-muted">Email</dt>
            <dd className="text-base font-medium [overflow-wrap:anywhere]">{user.email}</dd>
          </div>
          {user.workspace.kind === 'team' && (
            <div>
              <dt className="text-muted">Team</dt>
              <dd className="text-base font-medium [overflow-wrap:anywhere]">
                {user.workspace.name}
              </dd>
            </div>
          )}
          <div>
            <dt className="text-muted">{user.workspace.kind === 'team' ? 'Role' : 'Type'}</dt>
            <dd>
              <span className="text-base font-medium">{standing(user)}</span>
              {about !== undefined && <p className="max-w-prose text-muted">{about}</p>}
            </dd>
          </div>
        </dl>
        <ChangePasswordForm />
      </div>
    </PageSection>
  )
}
