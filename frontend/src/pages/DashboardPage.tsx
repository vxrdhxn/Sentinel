import {
  useFindingsMatching,
  useFindingSummary,
  useRefreshAfterScans,
  useScans,
} from '../api/queries.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { primaryButtonClass } from '../components/styles.ts'
import { BarChart } from '../dashboard/BarChart.tsx'
import { DashboardFigures } from '../dashboard/DashboardFigures.tsx'
import {
  findingsLink,
  MAX_TARGET_BARS,
  MAX_URGENT_ROWS,
  OPEN_URGENT_FILTERS,
  resolvedCount,
  severityBars,
  statusBars,
  targetBars,
} from '../dashboard/summary.ts'
import { SeverityRing } from '../dashboard/SeverityRing.tsx'
import { TrendCharts } from '../dashboard/TrendCharts.tsx'
import { UrgentFindings } from '../dashboard/UrgentFindings.tsx'
import { Link } from '../navigation/links.tsx'
import { isScanCancellable } from '../scans/format.ts'
import { ScansTable } from '../scans/ScansTable.tsx'

const RECENT_SCAN_COUNT = 5

/** How often recent scans refresh while any of them is still in progress. */
const ACTIVE_REFRESH_MS = 5000

export function DashboardPage() {
  const summary = useFindingSummary()
  const urgent = useFindingsMatching(OPEN_URGENT_FILTERS, MAX_URGENT_ROWS)
  const scans = useScans(
    { limit: RECENT_SCAN_COUNT },
    {
      refetchInterval: (query) =>
        query.state.data?.items.some(isScanCancellable) ? ACTIVE_REFRESH_MS : false,
    },
  )
  useRefreshAfterScans(scans.data?.items)

  const header = (
    <PageHeader
      title="Dashboard"
      description="An overview of secret exposure across your targets."
    />
  )

  if (summary.isPending || scans.isPending || urgent.isPending) {
    return (
      <>
        {header}
        <SheetLoading label="Loading dashboard…" />
      </>
    )
  }

  if (summary.isError || scans.isError || urgent.isError) {
    const error = summary.error ?? scans.error ?? urgent.error
    return (
      <>
        {header}
        <ErrorState
          title="Could not load the dashboard"
          message={error?.message ?? 'Something went wrong. Please try again.'}
          onRetry={() => {
            void summary.refetch()
            void scans.refetch()
            void urgent.refetch()
          }}
        />
      </>
    )
  }

  if (scans.data.total === 0 && summary.data.total === 0) {
    return (
      <>
        {header}
        <EmptyState
          title="No scans yet"
          description="Run a scan to see an overview of your findings here."
          action={
            <Link to="/scans" className={primaryButtonClass}>
              Start a scan
            </Link>
          }
        />
      </>
    )
  }

  const targets = targetBars(summary.data)
  const hiddenTargets = summary.data.by_target.length - targets.length

  return (
    <>
      {header}
      <DashboardFigures
        openUrgent={urgent.total}
        total={summary.data.total}
        resolved={resolvedCount(summary.data)}
      />

      <div className="board">
        <div className="board-side grid gap-4">
          <UrgentFindings findings={urgent.items} total={urgent.total} />
          <SeverityRing bars={severityBars(summary.data)} />
        </div>
        <TrendCharts />
      </div>

      <div className="mt-4 grid gap-4">
        <div className="grid gap-4 lg:grid-cols-2">
          <BarChart title="Findings by status" bars={statusBars(summary.data)} />
          <BarChart
            title="Findings by target"
            bars={targets}
            footer={
              hiddenTargets > 0 ? (
                <>
                  Top {MAX_TARGET_BARS} targets shown; {hiddenTargets} more on the{' '}
                  <Link to={findingsLink({})} className="text-accent-ink">
                    findings page
                  </Link>
                  .
                </>
              ) : undefined
            }
          />
        </div>

        <PageSection
          title="Recent scans"
          action={
            <Link to="/scans" className="text-accent-ink">
              View all scans
            </Link>
          }
        >
          {scans.data.items.length > 0 ? (
            <ScansTable scans={scans.data.items} updating={false} />
          ) : (
            <p className="text-muted">No scans yet. Findings were recorded without a scan.</p>
          )}
        </PageSection>
      </div>
    </>
  )
}
