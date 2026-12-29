import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { lastAccountType } from '../auth/account.ts'
import { AccountTypeSwitch } from '../auth/AccountTypeSwitch.tsx'
import { accountTypeFrom, safeRedirect, type LoginLocationState } from '../auth/redirect.ts'
import { SignInForm } from '../auth/SignInForm.tsx'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { ProductPanel } from '../landing/ProductPanel.tsx'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'

const NOTICES: Record<NonNullable<LoginLocationState['reason']>, string> = {
  expired: 'Your session has expired. Please log in again.',
  signed_out: 'You have been logged out.',
}

/** Logging in, beside a picture of the dashboard it leads to. */
export function LoginPage() {
  const location = useLocation()
  const state = (location.state ?? {}) as LoginLocationState
  const destination = safeRedirect(state.from)
  const wasSignedIn = useCarryIntoApp(destination)
  const [accountType, setAccountType] = useState(
    () => accountTypeFrom(state.accountType) ?? lastAccountType(),
  )

  if (wasSignedIn) return <Navigate to={destination} replace />

  return (
    <EntryLayout
      title="Log in to Sentinel"
      lead="Pick up where the last scan left off."
      colour="purple"
      form={
        <>
          {state.reason && (
            <p role="status" className="rounded-md bg-accent-soft px-3 py-2 text-sm">
              {NOTICES[state.reason]}
            </p>
          )}
          <AccountTypeSwitch value={accountType} onChange={setAccountType} />
          <SignInForm accountType={accountType} />
          <p className="text-sm text-muted">
            No account?{' '}
            <Link to="/register" state={{ accountType }} className="text-accent-ink">
              Sign up
            </Link>
          </p>
        </>
      }
    >
      <p className="entry-words">
        Finds leaked credentials. <br />
        Proves they are gone.
      </p>
      <div className="entry-product">
        <ProductPanel />
      </div>
    </EntryLayout>
  )
}
