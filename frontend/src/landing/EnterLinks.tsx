import { useSession } from '../auth/session-context.ts'
import { callClass, primaryButtonClass, primaryCallClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'

interface EnterLinkProps {
  className?: string
  /** In the bar: only "Dashboard" on a phone, where there is no room for more. */
  brief?: boolean
}

/** The way into the app: the login page, or the dashboard for someone already signed in. */
export function EnterLink({ className = primaryButtonClass, brief = false }: EnterLinkProps) {
  const signedIn = useSession().status === 'authenticated'
  if (!signedIn) {
    return (
      <Link to="/login" className={className}>
        Log in
      </Link>
    )
  }
  if (brief) {
    return (
      <Link to="/" aria-label="Open the dashboard" className={className}>
        <span className="sm:hidden">Dashboard</span>
        <span className="max-sm:hidden">Open the dashboard</span>
      </Link>
    )
  }
  return (
    <Link to="/" className={className}>
      Open the dashboard
    </Link>
  )
}

/**
 * The way to the sign-up page. Always there: where the server does not allow it, that page says
 * who to ask for an account.
 */
export function JoinLink({ className }: { className: string }) {
  const signedIn = useSession().status === 'authenticated'
  if (signedIn) return null
  return (
    <Link to="/register" className={className}>
      Sign up
    </Link>
  )
}

/** Both, side by side: a square and a pill. */
export function EnterLinks() {
  return (
    <div className="flex flex-wrap justify-center">
      <EnterLink className={primaryCallClass} />
      <JoinLink className={callClass} />
    </div>
  )
}
