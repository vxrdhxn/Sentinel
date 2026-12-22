import { useId } from 'react'

import { useAIAnalysis, useAIStatus, useRequestAIAnalysis } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { buttonClass } from '../components/styles.ts'
import { formatDateTime } from './events.ts'

const VERDICTS: Record<string, string> = {
  likely_real: 'Likely a real credential',
  likely_false_positive: 'Likely a false positive',
  uncertain: 'Uncertain',
}

/** A language model's assessment of the finding (AI-assisted analysis). Advice only. */
export function AIAnalysisPanel({ findingId }: { findingId: string }) {
  const headingId = useId()
  const { user } = useSession()
  const status = useAIStatus()
  const analysis = useAIAnalysis(findingId)
  const request = useRequestAIAnalysis(findingId)
  const canRequest = user !== null && user.role !== 'viewer'
  const enabled = status.data?.enabled === true
  const provider = status.data?.provider ?? 'The AI provider'

  if (!enabled && analysis.data == null) return null
  const data = analysis.data

  return (
    <section
      aria-labelledby={headingId}
      className="rounded-lg border border-border bg-surface p-4 text-sm"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id={headingId} className="font-semibold">
          AI assessment
        </h2>
        {enabled && canRequest && (
          <button
            type="button"
            className={buttonClass}
            disabled={request.isPending}
            onClick={() => {
              request.mutate(undefined)
            }}
          >
            {request.isPending
              ? `Asking ${provider}…`
              : data == null
                ? 'Analyze with AI'
                : 'Analyze again'}
          </button>
        )}
      </div>
      {request.error !== null && (
        <p role="alert" className="mb-2 text-danger">
          {request.error.message}
        </p>
      )}
      {data == null ? (
        <p className="text-muted">
          {provider} can assess whether this looks like a real credential and how urgent it is. Only
          the finding&apos;s metadata is sent, never the secret value.
        </p>
      ) : (
        <div className="space-y-2">
          <p>
            <span className="font-medium">{VERDICTS[data.verdict] ?? data.verdict}</span>, priority{' '}
            <span className="font-medium">{data.priority}</span>
          </p>
          <p>{data.summary}</p>
          <details>
            <summary className="cursor-pointer text-muted">Why</summary>
            <p className="mt-1">{data.reasoning}</p>
          </details>
          <ol aria-label="Suggested steps" className="list-decimal space-y-1 pl-5">
            {data.remediation_steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <p className="text-xs text-muted">
            {data.model}, asked by {data.requested_by} on {formatDateTime(data.created_at)}. Advice
            only: it does not change the finding.
          </p>
        </div>
      )}
    </section>
  )
}
