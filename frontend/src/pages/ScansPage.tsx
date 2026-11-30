import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function ScansPage() {
  return (
    <>
      <PageHeader title="Scans" description="Start scans and review their history." />
      <EmptyState title="No scans yet" description="Scans you start will appear here." />
    </>
  )
}
