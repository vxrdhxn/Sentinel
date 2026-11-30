import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function FindingsPage() {
  return (
    <>
      <PageHeader title="Findings" description="Secrets discovered across your targets." />
      <EmptyState
        title="No findings yet"
        description="Findings from completed scans will appear here."
      />
    </>
  )
}
