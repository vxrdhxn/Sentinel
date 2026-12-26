import { useCancelScan } from '../api/queries.ts'
import type { ScanStatus } from '../api/types.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { buttonClass, primaryButtonClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'
import { isScanCancellable } from './format.ts'
import { outcomeOf } from './outcome.ts'
import { ScanStages } from './ScanStages.tsx'

function CancelScan({ scanId }: { scanId: string }) {
  const mutation = useCancelScan(scanId)
  return (
    <div>
      <Button
        disabled={mutation.isPending}
        onClick={() => {
          mutation.mutate()
        }}
      >
        {mutation.isPending ? 'Cancelling…' : 'Cancel scan'}
      </Button>
      {mutation.error !== null && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {mutation.error.message}
        </p>
      )}
    </div>
  )
}

/** What can be done next: stop the scan, read what it found, or run it again. */
function NextStep({ scan }: { scan: ScanStatus }) {
  const { user } = useSession()
  const canScan = user !== null && user.role !== 'viewer'
  const target = encodeURIComponent(scan.target_id)
  const completed = scan.status === 'completed'

  if (isScanCancellable(scan)) return canScan && <CancelScan scanId={scan.scan_id} />
  return (
    <div className="flex flex-wrap gap-2">
      {completed && (
        <Link to={`/findings?target=${target}`} className={primaryButtonClass}>
          View findings for {scan.target_id}
        </Link>
      )}
      {canScan && (
        <Link
          to={`/scans?target=${target}`}
          className={completed ? buttonClass : primaryButtonClass}
        >
          Scan again
        </Link>
      )}
    </div>
  )
}

/** What the scan is doing or what came of it, how long it took, and what to do next. */
export function ScanOutcomePanel({ scan }: { scan: ScanStatus }) {
  const outcome = outcomeOf(scan)
  const failed = scan.status === 'failed'

  return (
    <section aria-labelledby="outcome-heading" className="mt-8">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div role="status">
          <h2
            id="outcome-heading"
            className={`text-headline font-semibold tracking-tight ${failed ? 'text-danger' : ''}`}
          >
            {outcome.headline}
          </h2>
          <p className="mt-2 max-w-prose text-muted">{outcome.note}</p>
        </div>
        <NextStep scan={scan} />
      </div>

      {failed && scan.error !== null && (
        <p role="alert" className="scan-error [overflow-wrap:anywhere]">
          {scan.error}
        </p>
      )}

      <ScanStages scan={scan} />
    </section>
  )
}
