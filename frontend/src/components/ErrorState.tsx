import { Button } from './Button.tsx'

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
      className="flex flex-col items-center rounded-lg border border-danger bg-danger-soft px-6 py-12 text-center"
    >
      <h2 className="text-base font-medium text-danger">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-fg">{message}</p>
      {onRetry !== undefined && (
        <div className="mt-4">
          <Button onClick={onRetry}>Try again</Button>
        </div>
      )}
    </div>
  )
}
