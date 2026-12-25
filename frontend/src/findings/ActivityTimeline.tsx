import { useFindingEvents } from '../api/queries.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { describeEvent, formatDateTime } from './events.ts'

export function ActivityTimeline({ findingId }: { findingId: string }) {
  const events = useFindingEvents(findingId)

  return (
    <PageSection title="Activity">
      {events.isPending ? (
        <LoadingState label="Loading activity…" />
      ) : events.isError ? (
        <ErrorState
          title="Could not load activity"
          message={events.error.message}
          onRetry={() => {
            void events.refetch()
          }}
        />
      ) : events.data.items.length === 0 ? (
        <p className="text-sm text-muted">No activity yet.</p>
      ) : (
        <ol aria-label="Activity" className="timeline">
          {events.data.items.map((event) => (
            <li key={event.id} className="timeline-event" data-verification={event.to_verification}>
              <p className="text-sm font-medium">{describeEvent(event)}</p>
              {event.comment !== null && (
                <p className="mt-1 text-sm whitespace-pre-wrap text-fg">{event.comment}</p>
              )}
              <p className="mt-1 text-xs text-muted">
                {event.actor} ·{' '}
                <time dateTime={event.created_at}>{formatDateTime(event.created_at)}</time>
              </p>
            </li>
          ))}
        </ol>
      )}
    </PageSection>
  )
}
