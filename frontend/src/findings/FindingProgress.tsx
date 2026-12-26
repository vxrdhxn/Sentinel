import { useFindingEvents } from '../api/queries.ts'
import type { Finding } from '../api/types.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { primaryButtonClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'
import { formatDate } from './format.ts'
import { progressOf, type ProgressStep } from './progress.ts'
import { standingOf } from './verification.ts'

function stepNote(step: ProgressStep): string {
  if (step.state === 'skipped') return 'Skipped'
  if (step.at !== null) return formatDate(step.at)
  return step.state === 'ahead' ? 'Not yet' : ''
}

interface FindingProgressProps {
  finding: Finding
  /** Goes to the status form, which is far down the page on small screens. */
  onChangeStatus: () => void
}

/** Where the finding stands between found and proven gone, and what moves it on. */
export function FindingProgress({ finding, onChangeStatus }: FindingProgressProps) {
  const { user } = useSession()
  const events = useFindingEvents(finding.id)
  const progress = progressOf(finding, events.data?.items)
  const canChange = user !== null && user.role !== 'viewer'

  return (
    <section
      aria-labelledby="progress-heading"
      className="progress"
      data-standing={standingOf(finding)}
    >
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div aria-live="polite">
          <h2 id="progress-heading" className="text-headline font-semibold tracking-tight">
            {progress.headline}
          </h2>
          <p className="mt-2 max-w-prose text-muted">{progress.next}</p>
        </div>
        {progress.needsRescan && canChange && (
          <Link
            to={`/scans?target=${encodeURIComponent(finding.repository)}`}
            className={primaryButtonClass}
          >
            Rescan {finding.repository}
          </Link>
        )}
        {canChange && finding.allowed_transitions.length > 0 && (
          <Button variant="primary" onClick={onChangeStatus} className="lg:hidden">
            Change status
          </Button>
        )}
      </div>

      <ol aria-label="Progress" className="progress-steps">
        {progress.steps.map((step) => (
          <li
            key={step.label}
            className="progress-step"
            data-state={step.state}
            aria-current={step.state === 'current' ? 'step' : undefined}
          >
            <span className="progress-label">{step.label}</span>
            <span className="text-xs text-muted">{stepNote(step)}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
