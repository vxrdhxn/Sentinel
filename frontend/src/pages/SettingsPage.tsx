import { mayUseServer } from '../auth/account.ts'
import { useSession } from '../auth/session-context.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { AccountSection } from '../settings/AccountSection.tsx'
import { PluginsSection } from '../settings/PluginsSection.tsx'
import { ServerSection } from '../settings/ServerSection.tsx'

/** Your account, and for whoever runs the server the configuration the server is running with. */
export function SettingsPage() {
  const { user } = useSession()
  const showServer = mayUseServer(user)
  return (
    <>
      <PageHeader
        title="Settings"
        description={showServer ? "Your account and the server's configuration." : 'Your account.'}
      />
      <div className="space-y-12">
        {user !== null && <AccountSection user={user} />}
        {showServer && <PluginsSection />}
        {showServer && <ServerSection />}
      </div>
    </>
  )
}
