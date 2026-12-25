import { useState, type SyntheticEvent } from 'react'

import { useTargets } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'
import { inputClass, selectClass } from '../components/styles.ts'
import {
  hasActiveFilters,
  SEARCH_MAX_LENGTH,
  SEVERITIES,
  STATUSES,
  type FindingFilters,
} from './filters.ts'
import { SEVERITY_LABELS, STATUS_LABELS } from './format.ts'

interface FilterSelectProps {
  label: string
  value: string | undefined
  options: { value: string; label: string }[]
  onChange: (value: string | undefined) => void
}

function FilterSelect({ label, value, options, onChange }: FilterSelectProps) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-muted">
      {label}
      <select
        value={value ?? ''}
        onChange={(event) => {
          onChange(event.target.value === '' ? undefined : event.target.value)
        }}
        className={`${selectClass} w-full`}
        data-active={value !== undefined}
      >
        <option value="">All</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

function SearchBox({
  value,
  onSearch,
}: {
  value: string | undefined
  onSearch: (query: string | undefined) => void
}) {
  const [text, setText] = useState(value ?? '')

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const query = text.trim()
    onSearch(query === '' ? undefined : query)
  }

  return (
    <form
      role="search"
      aria-label="Search findings"
      onSubmit={submit}
      className="filter-search flex items-end gap-2"
    >
      <label className="flex flex-1 flex-col gap-1 text-xs font-medium text-muted">
        Search
        <input
          type="search"
          value={text}
          maxLength={SEARCH_MAX_LENGTH}
          placeholder="Path, repository, owner or type"
          onChange={(event) => {
            setText(event.target.value)
          }}
          className={inputClass}
        />
      </label>
      <Button type="submit">Search</Button>
    </form>
  )
}

interface FindingFilterBarProps {
  filters: FindingFilters
  onChange: (changes: Partial<FindingFilters>) => void
  onClear: () => void
}

export function FindingFilterBar({ filters, onChange, onClear }: FindingFilterBarProps) {
  const targets = useTargets()
  const targetOptions = (targets.data?.items ?? []).map((target) => ({
    value: target.id,
    label: target.id,
  }))
  // Keep a target from the URL selectable even before (or without) the targets list.
  if (filters.target && !targetOptions.some((option) => option.value === filters.target)) {
    targetOptions.unshift({ value: filters.target, label: filters.target })
  }

  return (
    <section aria-label="Filters" className="filter-bar">
      <SearchBox
        // Reset the box when the URL's query changes, e.g. on Clear filters.
        key={filters.query ?? ''}
        value={filters.query}
        onSearch={(query) => {
          onChange({ query })
        }}
      />
      <FilterSelect
        label="Severity"
        value={filters.severity}
        options={SEVERITIES.map((value) => ({ value, label: SEVERITY_LABELS[value] }))}
        onChange={(value) => {
          onChange({ severity: value as FindingFilters['severity'] })
        }}
      />
      <FilterSelect
        label="Status"
        value={filters.status}
        options={STATUSES.map((value) => ({ value, label: STATUS_LABELS[value] }))}
        onChange={(value) => {
          onChange({ status: value as FindingFilters['status'] })
        }}
      />
      <FilterSelect
        label="Target"
        value={filters.target}
        options={targetOptions}
        onChange={(value) => {
          onChange({ target: value })
        }}
      />
      {hasActiveFilters(filters) && <Button onClick={onClear}>Clear filters</Button>}
    </section>
  )
}
