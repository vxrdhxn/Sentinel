import { useExportFindings } from '../api/queries.ts'
import { Button } from '../components/Button.tsx'
import { saveFile } from './download.ts'
import type { FindingFilters } from './filters.ts'

/** Downloads every finding matching the current filters as CSV (#148). */
export function ExportButton({ filters }: { filters: FindingFilters }) {
  const exportFindings = useExportFindings()
  const query = {
    q: filters.query,
    severity: filters.severity,
    status: filters.status,
    repository: filters.target,
  }
  const result = exportFindings.data

  return (
    <div className="flex flex-col items-end gap-1">
      <Button
        loading={exportFindings.isPending}
        onClick={() => {
          exportFindings.mutate(query, {
            onSuccess: (file) => {
              saveFile(file.blob, file.filename)
            },
          })
        }}
      >
        {exportFindings.isPending ? 'Exporting…' : 'Export CSV'}
      </Button>
      {exportFindings.isError && (
        <p role="alert" className="text-xs text-danger">
          {exportFindings.error.message}
        </p>
      )}
      {result !== undefined && (
        <p role="status" className="text-xs text-muted">
          {result.truncated
            ? `Exported the newest ${String(result.rows)} findings; narrow the filters for the rest.`
            : `Exported ${String(result.rows)} ${result.rows === 1 ? 'finding' : 'findings'}.`}
        </p>
      )}
    </div>
  )
}
