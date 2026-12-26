import { useSession } from '../auth/session-context.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { AccountSection } from '../settings/AccountSection.tsx'
import { PluginsSection } from '../settings/PluginsSection.tsx'
import { ServerSection } from '../settings/ServerSection.tsx'

/** Your account, and for admins the configuration the server is running with. */
export function SettingsPage() {
  const { user } = useSession()
  const isAdmin = user?.role === 'admin'
  return (
    <>
      <PageHeader
        title="Settings"
        description={isAdmin ? "Your account and the server's configuration." : 'Your account.'}
      />
      <div className="space-y-12">
        {user !== null && <AccountSection user={user} />}
        {isAdmin && <PluginsSection />}
        {isAdmin && <ServerSection />}
      </div>
    </>
  )
}
