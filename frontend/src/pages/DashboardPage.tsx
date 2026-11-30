import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="An overview of secret exposure across your targets."
      />
      <EmptyState
        title="No data yet"
        description="Run a scan to see an overview of your findings here."
      />
    </>
  )
}
