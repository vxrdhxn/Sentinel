interface LoadingStateProps {
  label?: string
}

/** The lamp passes over a line while its content is on the way. */
export function LoadingState({ label = 'Loading…' }: LoadingStateProps) {
  return (
    <div role="status" aria-live="polite" className="flex flex-col items-center gap-3 py-12">
      <span aria-hidden="true" className="lamp-track h-0.5 w-40 bg-border text-fg" />
      <span className="text-sm text-muted">{label}</span>
    </div>
  )
}
