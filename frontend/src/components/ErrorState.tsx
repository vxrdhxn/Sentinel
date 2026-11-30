interface ErrorStateProps {
  title?: string
  message?: string
  /** When provided, a retry button is shown. */
  onRetry?: () => void
}

export function ErrorState({
  title = 'Something went wrong',
  message = 'Please try again.',
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center rounded-lg border border-danger/30 bg-danger-soft px-6 py-12 text-center"
    >
      <h2 className="text-base font-medium text-danger">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-muted">{message}</p>
      {onRetry !== undefined && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-fg hover:opacity-90 focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:outline-none"
        >
          Try again
        </button>
      )}
    </div>
  )
}
