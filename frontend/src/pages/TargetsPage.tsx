import { useState } from 'react'

import { useFindingSummary, useRefreshAfterScans, useScans, useTargets } from '../api/queries.ts'
import { mayUseServer } from '../auth/account.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { Link } from '../navigation/links.tsx'
import { isScanCancellable } from '../scans/format.ts'
import { lastScanByTarget, RECENT_SCAN_LIMIT } from '../targets/lastScans.ts'
import { TargetForm } from '../targets/TargetForm.tsx'
import { TargetsTable } from '../targets/TargetsTable.tsx'

/** How often the last scans refresh while any of them is still in progress. */
const ACTIVE_REFRESH_MS = 5000

interface Notice {
  change: 'Added' | 'Saved' | 'Deleted'
  targetId: string
}

function NoticeText({ change, targetId }: Notice) {
  return (
    <>
      {change} <span className="font-medium text-fg">{targetId}</span>.{' '}
      {change === 'Added' && (
        <Link to={`/scans?target=${encodeURIComponent(targetId)}`} className="ruled-link">
          Start a scan
        </Link>
      )}
    </>
  )
}

export function TargetsPage() {
  const { user } = useSession()
  const canScan = user !== null && user.role !== 'viewer'
  const canManage = user?.role === 'admin'
  const targets = useTargets()
  const summary = useFindingSummary()
  const scans = useScans(
    { limit: RECENT_SCAN_LIMIT },
    {
      refetchInterval: (query) =>
        query.state.data?.items.some(isScanCancellable) ? ACTIVE_REFRESH_MS : false,
    },
  )
  useRefreshAfterScans(scans.data?.items)
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)

  const noScanText = scans.isPending
    ? 'Loading…'
    : scans.isError
      ? 'Could not load'
      : scans.data.total > scans.data.items.length
        ? `Not in the last ${String(scans.data.items.length)} scans`
        : 'Never scanned'

  function openForm() {
    setNotice(null)
    setAdding(true)
  }

  return (
    <>
      <PageHeader
        title="Targets"
        description={
          mayUseServer(user)
            ? 'Repositories, clusters and AWS accounts that Sentinel can scan.'
            : 'Repositories that Sentinel can scan.'
        }
        actions={
          canManage && !adding ? (
            <Button variant="primary" onClick={openForm}>
              Add target
            </Button>
          ) : undefined
        }
      />

      {adding && (
        <TargetForm
          onSaved={(target) => {
            setAdding(false)
            setNotice({ change: 'Added', targetId: target.id })
          }}
          onCancel={() => {
            setAdding(false)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice !== null && <NoticeText {...notice} />}
      </p>

      {targets.isPending ? (
        <SheetLoading label="Loading targets…" />
      ) : targets.isError ? (
        <ErrorState
          title="Could not load targets"
          message={targets.error.message}
          onRetry={() => {
            void targets.refetch()
          }}
        />
      ) : targets.data.items.length === 0 ? (
        <EmptyState
          title="No targets yet"
          description={
            canManage
              ? 'Add a repository so Sentinel can scan it for exposed secrets.'
              : 'Targets that admins add will appear here.'
          }
          action={
            canManage && !adding ? (
              <Button onClick={openForm}>Add your first target</Button>
            ) : undefined
          }
        />
      ) : (
        <TargetsTable
          targets={targets.data.items}
          lastScans={lastScanByTarget(scans.data?.items ?? [])}
          noScanText={noScanText}
          findingCounts={
            summary.data && new Map(summary.data.by_target.map((row) => [row.target_id, row.count]))
          }
          addedId={notice?.change === 'Added' ? notice.targetId : null}
          canScan={canScan}
          canManage={canManage}
          onSaved={(targetId) => {
            setNotice({ change: 'Saved', targetId })
          }}
          onDeleted={(targetId) => {
            setNotice({ change: 'Deleted', targetId })
          }}
        />
      )}
    </>
  )
}
