import { keepPreviousData } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'

import { useScans, useTargets } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { FilterSelect } from '../components/FilterSelect.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import {
  SCAN_PAGE_SIZE,
  SCAN_STATUSES,
  scanFiltersFromSearchParams,
  scanFiltersToQuery,
  scanFiltersToSearchParams,
  type ScanFilters,
} from '../scans/filters.ts'
import { isScanCancellable, SCAN_STATUS_LABELS } from '../scans/format.ts'
import { ScansTable } from '../scans/ScansTable.tsx'
import { StartScanForm } from '../scans/StartScanForm.tsx'

/** How often the history refreshes while any listed scan is still in progress. */
const ACTIVE_REFRESH_MS = 5000

export function ScansPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = scanFiltersFromSearchParams(searchParams)
  // Arriving from a target's "Start scan" link opens the form with that target selected.
  const [formOpen, setFormOpen] = useState(filters.target !== undefined)
  const { user } = useSession()
  const canScan = user !== null && user.role !== 'viewer'
  const targets = useTargets()
  const scans = useScans(scanFiltersToQuery(filters), {
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some(isScanCancellable) ? ACTIVE_REFRESH_MS : false,
  })

  function update(changes: Partial<ScanFilters>, { resetPage = true } = {}) {
    setSearchParams(
      scanFiltersToSearchParams({ ...filters, ...changes, ...(resetPage ? { page: 1 } : {}) }),
    )
  }

  const targetOptions = (targets.data?.items ?? []).map((target) => target.id)
  if (filters.target && !targetOptions.includes(filters.target))
    targetOptions.unshift(filters.target)

  const total = scans.data?.total ?? 0
  const items = scans.data?.items ?? []
  const firstItem = total === 0 ? 0 : (filters.page - 1) * SCAN_PAGE_SIZE + 1
  const lastItem = Math.min(filters.page * SCAN_PAGE_SIZE, total)
  const filtered = filters.target !== undefined || filters.status !== undefined

  return (
    <>
      <PageHeader
        title="Scans"
        description="Start scans and review their history."
        actions={
          canScan && !formOpen ? (
            <Button
              variant="primary"
              onClick={() => {
                setFormOpen(true)
              }}
            >
              Start scan
            </Button>
          ) : undefined
        }
      />

      {canScan && formOpen && (
        <StartScanForm
          initialTarget={filters.target}
          onCancel={() => {
            setFormOpen(false)
          }}
        />
      )}

      <section aria-label="Filters" className="filter-bar">
        <FilterSelect
          label="Target"
          value={filters.target}
          options={targetOptions.map((id) => ({ value: id, label: id }))}
          onChange={(target) => {
            update({ target })
          }}
        />
        <FilterSelect
          label="Status"
          value={filters.status}
          options={SCAN_STATUSES.map((status) => ({
            value: status,
            label: SCAN_STATUS_LABELS[status],
          }))}
          onChange={(value) => {
            update({ status: SCAN_STATUSES.find((status) => status === value) })
          }}
        />
        {filtered && (
          <Button
            onClick={() => {
              update({ target: undefined, status: undefined })
            }}
          >
            Clear filters
          </Button>
        )}
      </section>

      {scans.isPending ? (
        <SheetLoading label="Loading scans…" />
      ) : scans.isError ? (
        <ErrorState
          title="Could not load scans"
          message={scans.error.message}
          onRetry={() => {
            void scans.refetch()
          }}
        />
      ) : total === 0 ? (
        <EmptyState
          title={filtered ? 'No scans match these filters' : 'No scans yet'}
          description={
            filtered
              ? 'Try removing a filter.'
              : canScan
                ? 'Start a scan to look for exposed secrets.'
                : 'Scans that analysts start will appear here.'
          }
        />
      ) : items.length === 0 ? (
        <EmptyState
          title="This page is empty"
          description="There are fewer results than this page number."
          action={
            <Button
              onClick={() => {
                update({ page: 1 }, { resetPage: false })
              }}
            >
              Go to first page
            </Button>
          }
        />
      ) : (
        <div aria-busy={scans.isPlaceholderData}>
          <ScansTable scans={items} updating={scans.isPlaceholderData} />
          <nav
            aria-label="Pagination"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm"
          >
            <p className="text-muted">
              Showing {firstItem}–{lastItem} of {total}
            </p>
            <div className="flex gap-2">
              <Button
                disabled={filters.page <= 1}
                onClick={() => {
                  update({ page: filters.page - 1 }, { resetPage: false })
                }}
              >
                Previous
              </Button>
              <Button
                disabled={filters.page * SCAN_PAGE_SIZE >= total}
                onClick={() => {
                  update({ page: filters.page + 1 }, { resetPage: false })
                }}
              >
                Next
              </Button>
            </div>
          </nav>
        </div>
      )}
    </>
  )
}
