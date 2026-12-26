import { useAuthOptions } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { callClass, primaryButtonClass, primaryCallClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'

interface EnterLinkProps {
  className?: string
  /** In the bar: only "Dashboard" on a phone, where there is no room for more. */
  brief?: boolean
}

/** The way into the app: the sign-in page, or the dashboard for someone already signed in. */
export function EnterLink({ className = primaryButtonClass, brief = false }: EnterLinkProps) {
  const signedIn = useSession().status === 'authenticated'
  if (!signedIn) {
    return (
      <Link to="/login" className={className}>
        Sign in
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

/** Creating an account, where the server allows it. */
export function JoinLink({ className }: { className: string }) {
  const options = useAuthOptions()
  const signedIn = useSession().status === 'authenticated'
  if (signedIn || options.data?.self_registration !== true) return null
  return (
    <Link to="/register" className={className}>
      Create an account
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
