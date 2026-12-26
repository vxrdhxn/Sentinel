import type { ScanStatus } from '../api/types.ts'
import { useNow } from '../motion/useNow.ts'
import { isScanCancellable } from './format.ts'
import { stagesOf, type ScanStage } from './outcome.ts'

function stageTime(stage: ScanStage): string {
  if (stage.state === 'ahead') return 'Not yet'
  if (stage.state === 'skipped') return 'Never started'
  // The server's clock can be slightly ahead of this one, which leaves no duration yet.
  return stage.duration ?? (stage.state === 'active' ? '0s' : '—')
}

/** The scan's time as one line, to scale: how long it waited, then how long it scanned. */
export function ScanStages({ scan }: { scan: ScanStatus }) {
  const now = useNow(isScanCancellable(scan))
  const [wait, pass] = stagesOf(scan, now)
  const stages = [
    { id: 'wait', ...wait },
    { id: 'pass', ...pass },
  ]

  return (
    <div className="mt-8">
      <div aria-hidden="true" className="scan-line">
        {stages
          .filter((stage) => stage.share > 0)
          .map((stage) => (
            <span
              key={stage.id}
              data-stage={stage.id}
              data-state={stage.state}
              className={`scan-ink ${stage.state === 'active' ? 'lamp-track' : ''}`}
              style={{ flexGrow: stage.share }}
            />
          ))}
      </div>
      <ol aria-label="Time taken" className="mt-3 flex flex-wrap gap-x-10 gap-y-3">
        {stages.map((stage) => (
          <li
            key={stage.id}
            data-state={stage.state}
            aria-current={stage.state === 'active' ? 'step' : undefined}
          >
            <span className="flex items-center gap-2 text-xs text-muted">
              <span
                aria-hidden="true"
                data-stage={stage.id}
                data-state={stage.state}
                className="scan-ink scan-key"
              />
              {stage.label}
            </span>
            <span className="scan-stage-time">{stageTime(stage)}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}
