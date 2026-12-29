import { useState } from 'react'
import { useLocation } from 'react-router'

import { useInviteDetails } from '../api/queries.ts'
import { JoinForm } from '../auth/JoinForm.tsx'
import { ROLE_LABELS, useSession } from '../auth/session-context.ts'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { Button } from '../components/Button.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { ProductPanel } from '../landing/ProductPanel.tsx'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'
import { inviteToken } from '../team/inviteLink.ts'

const ROLE_REACH: Record<string, string> = {
  admin: 'As an admin you can add targets, start scans and write rules.',
  analyst: 'As an analyst you can start scans and work through findings.',
  viewer: 'As a viewer you can see every target, scan and finding.',
}

/** The invitation once it is known, or why it cannot be used. */
function Invitation({ token }: { token: string }) {
  const invite = useInviteDetails(token)
  useCarryIntoApp('/')

  if (token === '') {
    return (
      <p role="alert" className="text-sm">
        This link is incomplete. Copy the whole link you were sent, or ask for a new one.
      </p>
    )
  }
  if (invite.isPending) {
    // About as tall as the form, so the page below does not jump when it arrives.
    return (
      <div className="min-h-84">
        <LoadingState label="Opening your invitation…" />
      </div>
    )
  }
  if (invite.isError) {
    return invite.error.kind === 'not_found' ? (
      <p role="alert" className="text-sm">
        This invitation was already used, withdrawn or has expired. Ask the team’s owner for a new
        one.
      </p>
    ) : (
      <ErrorState
        title="Could not open the invitation"
        message={invite.error.message}
        onRetry={() => void invite.refetch()}
      />
    )
  }
  return (
    <>
      <p className="text-sm">
        You are invited to <strong className="font-medium">{invite.data.team}</strong> as{' '}
        <strong className="font-medium">{ROLE_LABELS[invite.data.role]}</strong>.{' '}
        <span className="text-muted">{ROLE_REACH[invite.data.role]}</span>
      </p>
      <JoinForm token={token} invite={invite.data} />
    </>
  )
}

/** Opened from an invitation link: creates an account inside the team that sent it. */
export function JoinPage() {
  const { status, user, signOut } = useSession()
  const { hash } = useLocation()
  // Whoever joins is logged in at the end, so only what was true at the start counts.
  const [occupied, setOccupied] = useState(status === 'authenticated')

  return (
    <EntryLayout
      title="Join your team"
      lead="Choose a password, and you are in."
      colour="neon"
      form={
        occupied ? (
          <>
            <p className="text-sm">
              You are logged in as <span className="font-medium">{user?.email}</span>. An invitation
              creates a new account, so log out first.
            </p>
            <Button
              variant="primary"
              onClick={() => {
                signOut()
                setOccupied(false)
              }}
            >
              Log out and continue
            </Button>
          </>
        ) : (
          <>
            <Invitation token={inviteToken(hash)} />
            <p className="text-sm text-muted">
              Already joined?{' '}
              <Link to="/login" className="text-accent-ink">
                Log in
              </Link>
            </p>
          </>
        )
      }
    >
      <p className="entry-words">
        Same findings. <br />
        Shared work.
      </p>
      <div className="entry-product">
        <ProductPanel />
      </div>
    </EntryLayout>
  )
}
