import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useAuthOptions } from '../api/queries.ts'
import type { AccountType } from '../api/types.ts'
import { AccountTypeSwitch } from '../auth/AccountTypeSwitch.tsx'
import { accountTypeFrom, type LoginLocationState } from '../auth/redirect.ts'
import { RegisterForm } from '../auth/RegisterForm.tsx'
import { RoleCards } from '../auth/RoleCards.tsx'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { ProductPanel } from '../landing/ProductPanel.tsx'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'

interface RegistrationProps {
  accountType: AccountType
  onAccountType: (accountType: AccountType) => void
}

/** The form, or why there is none: whoever runs the server can turn self-registration off. */
function Registration({ accountType, onAccountType }: RegistrationProps) {
  const options = useAuthOptions()

  if (options.isPending) {
    // About as tall as the form, so the page below does not jump when it arrives.
    return (
      <div className="min-h-84">
        <LoadingState label="Loading…" />
      </div>
    )
  }
  if (options.isError) {
    return (
      <ErrorState
        title="Could not load the form"
        message={options.error.message}
        onRetry={() => void options.refetch()}
      />
    )
  }
  if (!options.data.self_registration) {
    return (
      <p className="text-sm text-muted">
        This server is not open for sign-ups. To join a team, ask its owner for an invitation.
      </p>
    )
  }
  return (
    <>
      <AccountTypeSwitch value={accountType} onChange={onAccountType} />
      <RegisterForm accountType={accountType} />
      {accountType === 'team' && (
        <p className="text-sm text-muted">
          Joining a team that already exists? Ask its owner for an invitation link instead.
        </p>
      )}
    </>
  )
}

/** Self-registration (#127): an account of one's own, or a new team to invite others to. */
export function RegisterPage() {
  const state = (useLocation().state ?? {}) as LoginLocationState
  const wasSignedIn = useCarryIntoApp('/')
  const [accountType, setAccountType] = useState<AccountType>(
    () => accountTypeFrom(state.accountType) ?? 'personal',
  )
  const team = accountType === 'team'

  if (wasSignedIn) return <Navigate to="/" replace />

  return (
    <EntryLayout
      title="Sign up for Sentinel"
      lead={
        team
          ? 'You decide who joins and what they can do.'
          : 'A space of your own. Nobody else can see what is in it.'
      }
      colour={team ? 'neon' : 'purple'}
      form={
        <>
          <Registration accountType={accountType} onAccountType={setAccountType} />
          <p className="text-sm text-muted">
            Already have an account?{' '}
            <Link to="/login" state={{ accountType }} className="text-accent-ink">
              Log in
            </Link>
          </p>
        </>
      }
    >
      {team ? (
        <>
          <p className="entry-words">Everyone can look. Fewer can touch.</p>
          <RoleCards />
        </>
      ) : (
        <>
          <p className="entry-words">
            Your findings. <br />
            Only yours.
          </p>
          <div className="entry-product">
            <ProductPanel />
          </div>
        </>
      )}
    </EntryLayout>
  )
}
