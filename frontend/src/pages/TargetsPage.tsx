import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function TargetsPage() {
  return (
    <>
      <PageHeader title="Targets" description="Repositories that Sentinel can scan." />
      <EmptyState
        title="No targets yet"
        description="Registered repository targets will appear here."
      />
    </>
  )
}
