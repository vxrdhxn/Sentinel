import { keepPreviousData } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'

import { useFindings } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { selectClass } from '../components/styles.ts'
import { ExportButton } from '../findings/ExportButton.tsx'
import {
  filtersFromSearchParams,
  filtersToQuery,
  filtersToSearchParams,
  hasActiveFilters,
  PAGE_SIZES,
  type FindingFilters,
} from '../findings/filters.ts'
import { FindingFilterBar } from '../findings/FindingFilterBar.tsx'
import { FindingsTable } from '../findings/FindingsTable.tsx'

export function FindingsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = filtersFromSearchParams(searchParams)
  const findings = useFindings(filtersToQuery(filters), { placeholderData: keepPreviousData })

  function update(changes: Partial<FindingFilters>, { resetPage = true } = {}) {
    const next = { ...filters, ...changes, ...(resetPage ? { page: 1 } : {}) }
    setSearchParams(filtersToSearchParams(next))
  }

  function clearFilters() {
    update({ query: undefined, severity: undefined, status: undefined, target: undefined })
  }

  const data = findings.data
  const total = data?.total ?? 0
  const items = data?.items ?? []
  const firstItem = total === 0 ? 0 : (filters.page - 1) * filters.pageSize + 1
  const lastItem = Math.min(filters.page * filters.pageSize, total)
  const hasPrevious = filters.page > 1
  const hasNext = filters.page * filters.pageSize < total

  return (
    <>
      <PageHeader
        title="Findings"
        description="Secrets discovered across your targets."
        actions={<ExportButton filters={filters} />}
      />

      <FindingFilterBar filters={filters} onChange={update} onClear={clearFilters} />

      {findings.isPending ? (
        <SheetLoading label="Loading findings…" />
      ) : findings.isError ? (
        <ErrorState
          title="Could not load findings"
          message={findings.error.message}
          onRetry={() => {
            void findings.refetch()
          }}
        />
      ) : total === 0 ? (
        hasActiveFilters(filters) ? (
          <EmptyState
            title="No findings match these filters"
            description="Try removing a filter to see more results."
            action={<Button onClick={clearFilters}>Clear filters</Button>}
          />
        ) : (
          <EmptyState
            title="No findings yet"
            description="Findings from completed scans will appear here."
          />
        )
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
        <div aria-busy={findings.isPlaceholderData}>
          <FindingsTable findings={items} updating={findings.isPlaceholderData} />

          <nav
            aria-label="Pagination"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm"
          >
            <p className="text-muted" aria-live="polite">
              Showing {firstItem}–{lastItem} of {total}
            </p>
            <div className="flex items-center gap-2">
              <label className="flex items-center gap-2 text-muted">
                Per page
                <select
                  value={filters.pageSize}
                  onChange={(event) => {
                    update({ pageSize: Number(event.target.value) })
                  }}
                  className={selectClass}
                >
                  {PAGE_SIZES.map((size) => (
                    <option key={size} value={size}>
                      {size}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                disabled={!hasPrevious}
                onClick={() => {
                  update({ page: filters.page - 1 }, { resetPage: false })
                }}
              >
                Previous
              </Button>
              <Button
                disabled={!hasNext}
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
