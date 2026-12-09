import { useId } from 'react'

import { useScanPlatformCheck } from '../api/queries.ts'
import type { PlatformCheck } from '../api/types.ts'
import { formatDateTime } from '../findings/events.ts'

const PLATFORM_NAMES: Record<string, string> = {
  github: 'GitHub',
  gitlab: 'GitLab',
  bitbucket: 'Bitbucket',
}

const STATE_LABELS: Record<string, string> = {
  pending: 'Pending',
  success: 'Passed',
  failure: 'Failed',
  error: 'Error',
}

function requestLabel(check: PlatformCheck): string {
  if (check.pull_request === null) return `push to ${check.branch}`
  const kind = check.platform === 'gitlab' ? 'merge request !' : 'pull request #'
  return `${kind}${String(check.pull_request)} (${check.branch})`
}

/** Which push or pull request started the scan, and the commit status sent back. */
export function PlatformCheckPanel({ scanId, finished }: { scanId: string; finished: boolean }) {
  const headingId = useId()
  // Poll with the scan, so the reported state appears when the scan ends.
  const check = useScanPlatformCheck(scanId, { refetchInterval: finished ? false : 2000 })
  if (check.data == null) return null
  const data = check.data
  const platform = PLATFORM_NAMES[data.platform] ?? data.platform

  return (
    <section
      aria-labelledby={headingId}
      className="mt-4 rounded-lg border border-border bg-surface p-4 text-sm"
    >
      <h2 id={headingId} className="mb-2 font-semibold">
        {platform} check
      </h2>
      <p>
        Started by a {platform} {requestLabel(data)} in{' '}
        <span className="font-mono">{data.repository}</span>, commit{' '}
        <code className="font-mono">{data.commit_sha.slice(0, 12)}</code>.
      </p>
      <p className="mt-2">
        Commit status: <span className="font-medium">{STATE_LABELS[data.state] ?? data.state}</span>
        {data.description !== null && <span className="text-muted">: {data.description}</span>}
      </p>
      {data.report_error !== null ? (
        <p role="alert" className="mt-1 text-danger">
          {platform} did not accept the status ({data.report_error}). Check the token in the server
          configuration.
        </p>
      ) : (
        data.reported_at !== null && (
          <p className="mt-1 text-xs text-muted">Reported {formatDateTime(data.reported_at)}</p>
        )
      )}
    </section>
  )
}
