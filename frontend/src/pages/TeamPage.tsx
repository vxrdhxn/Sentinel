import { useState } from 'react'

import { useInvites, useTeammates } from '../api/queries.ts'
import type { InviteCreated } from '../api/types.ts'
import { managesPeople } from '../auth/account.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { ShownOnce } from '../components/ShownOnce.tsx'
import { inviteLink } from '../team/inviteLink.ts'
import { InviteForm } from '../team/InviteForm.tsx'
import { InvitesTable } from '../team/InvitesTable.tsx'
import { PeopleTable } from '../team/PeopleTable.tsx'

/** Who is in the team and what they may do. Only the team's owner can use it. */
export function TeamPage() {
  const { user } = useSession()
  const allowed = managesPeople(user)
  const people = useTeammates(allowed)
  const invites = useInvites(allowed)
  const [inviting, setInviting] = useState(false)
  /** Holds the link's token, so it is dropped as soon as its panel is closed. */
  const [created, setCreated] = useState<InviteCreated | null>(null)
  const [addedId, setAddedId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (user === null || !allowed) {
    return (
      <>
        <PageHeader title="Team" />
        <EmptyState
          title={
            user?.workspace.kind === 'team'
              ? 'Only the owner manages the team'
              : 'This is a personal account'
          }
          description={
            user?.workspace.kind === 'team'
              ? 'Ask whoever started the team to invite people or change a role.'
              : 'Only you can see what is in it. To work with others, sign up for a team with another email address.'
          }
        />
      </>
    )
  }

  return (
    <>
      <PageHeader
        title="Team"
        description={`Everyone in ${user.workspace.name} sees the same targets, scans and findings. Their role decides what they can change.`}
        actions={
          inviting || created !== null ? undefined : (
            <Button
              variant="primary"
              onClick={() => {
                setNotice(null)
                setInviting(true)
              }}
            >
              Invite someone
            </Button>
          )
        }
      />

      {inviting && (
        <InviteForm
          onCreated={(result) => {
            setInviting(false)
            setCreated(result)
            setAddedId(result.id)
          }}
          onCancel={() => {
            setInviting(false)
          }}
        />
      )}

      {created !== null && (
        <ShownOnce
          label="New invitation"
          heading={<>Send this link to {created.email}</>}
          valueLabel="Invitation link"
          value={inviteLink(created.token)}
          noun="link"
          onClose={() => {
            setCreated(null)
          }}
        >
          Sentinel does not send emails, so send it yourself. It works once, for 7 days, and is
          shown only now.
        </ShownOnce>
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>

      {people.isPending ? (
        <SheetLoading label="Loading your team…" />
      ) : people.isError ? (
        <ErrorState
          title="Could not load your team"
          message={people.error.message}
          onRetry={() => {
            void people.refetch()
          }}
        />
      ) : (
        <PeopleTable people={people.data.items} onChanged={setNotice} />
      )}

      {invites.isError ? (
        <ErrorState
          title="Could not load the invitations"
          message={invites.error.message}
          onRetry={() => {
            void invites.refetch()
          }}
        />
      ) : (
        invites.data !== undefined &&
        invites.data.items.length > 0 && (
          <section aria-labelledby="open-invitations" className="mt-10">
            <h2 id="open-invitations" className="mb-3 text-lg font-semibold tracking-tight">
              Open invitations
            </h2>
            <InvitesTable invites={invites.data.items} addedId={addedId} onChanged={setNotice} />
          </section>
        )
      )}
    </>
  )
}
